import hashlib
import json
import logging
import re
from collections.abc import Mapping, MutableMapping
from datetime import date
from typing import Protocol
from uuid import uuid4

from pydantic import BaseModel, ValidationError


_GROUP_ID = "24587"
_TABLES = (
    "colecao",
    "produto",
    "preco_diario",
    "cambio_diario",
    "cdi_diario",
)
_RAW_KEY_PATTERN = re.compile(
    r"raw/(?:tcgplayer|bcb_ptax|bcb_cdi)/"
    r"group_id=24587/data=(?P<date>\d{4}-\d{2}-\d{2})/"
    r"[a-z_]+\.json"
)
LOGGER = logging.getLogger(__name__)


class QuarantineS3Client(Protocol):
    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        IfNoneMatch: str,
    ) -> Mapping[str, object]: ...


def _raw_date(raw_key: str) -> str:
    match = _RAW_KEY_PATTERN.fullmatch(raw_key)
    if match is None:
        raise ValueError("Raw key must identify a supported source and group_id=24587")

    raw_date = match.group("date")
    try:
        date.fromisoformat(raw_date)
    except ValueError as error:
        raise ValueError("Raw key must contain a valid ISO date") from error
    return raw_date


def _validation_reason(error: ValidationError) -> str:
    details = error.errors(
        include_input=False,
        include_context=False,
        include_url=False,
    )
    return "; ".join(
        f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
        for detail in details
    )


def validate_or_quarantine(
    record: object,
    model: type[BaseModel],
    *,
    validation_data: object | None = None,
    table: str,
    raw_key: str,
    s3_client: QuarantineS3Client,
    bucket: str,
    rejection_counts: MutableMapping[str, int],
) -> BaseModel | None:
    if table not in _TABLES:
        raise ValueError(f"Unsupported silver table: {table}")
    raw_date = _raw_date(raw_key)

    try:
        candidate = record if validation_data is None else validation_data
        return model.model_validate(candidate)
    except ValidationError as error:
        reason = _validation_reason(error)
        record_body = json.dumps(
            record,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        record_hash = hashlib.sha256(record_body).hexdigest()
        quarantine_key = (
            f"quarentena/{table}/group_id={_GROUP_ID}/data={raw_date}/"
            f"{record_hash}-{uuid4().hex}.json"
        )
        quarantine_body = json.dumps(
            {"record": record, "reason": reason},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        s3_client.put_object(
            Bucket=bucket,
            Key=quarantine_key,
            Body=quarantine_body,
            IfNoneMatch="*",
        )
        rejection_counts[table] = rejection_counts.get(table, 0) + 1
        return None


def log_rejection_counts(rejection_counts: Mapping[str, int]) -> None:
    for table in _TABLES:
        LOGGER.info(
            "rejection_counts table=%s count=%d",
            table,
            rejection_counts.get(table, 0),
        )
