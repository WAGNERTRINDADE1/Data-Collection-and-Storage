import hashlib
import json
import logging
import re
from datetime import date
from enum import Enum
from typing import BinaryIO, Mapping, Protocol

from botocore.exceptions import ClientError


_GROUP_ID = "24587"
_RAW_KEY_PATTERN = re.compile(
    r"raw/(?P<source>tcgplayer|bcb_ptax|bcb_cdi)/"
    r"group_id=(?P<group_id>\d+)/"
    r"data=(?P<date>\d{4}-\d{2}-\d{2})/"
    r"(?P<filename>[a-z_]+\.json)"
)
_FILES_BY_SOURCE = {
    "tcgplayer": {"groups.json", "products.json", "prices.json"},
    "bcb_ptax": {"cotacao.json"},
    "bcb_cdi": {"cdi.json"},
}
_NOT_FOUND_CODES = {"404", "NoSuchKey", "NotFound"}
_PTAX_CORRECTION_KEY_PATTERN = re.compile(
    r"raw/bcb_ptax/group_id=24587/"
    r"data=(?P<date>\d{4}-\d{2}-\d{2})/cotacao\.json"
)
LOGGER = logging.getLogger(__name__)


class S3Client(Protocol):
    def head_object(self, *, Bucket: str, Key: str) -> Mapping[str, object]: ...

    def get_object(self, *, Bucket: str, Key: str) -> Mapping[str, BinaryIO]: ...

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        IfNoneMatch: str | None = None,
        IfMatch: str | None = None,
    ) -> Mapping[str, object]: ...


class RawObjectConflictError(RuntimeError):
    """Raised when an existing raw key contains different bytes."""


class PtaxCorrectionStatus(Enum):
    CORRECTED = "corrected"
    NO_CLOSING_BULLETIN = "no_closing_bulletin"
    OBJECT_NOT_EMPTY = "object_not_empty"
    OBJECT_MISSING = "object_missing"
    OBJECT_CHANGED = "object_changed"


def _validate_raw_key(key: str) -> None:
    match = _RAW_KEY_PATTERN.fullmatch(key)
    if match is None:
        raise ValueError("Raw key must use a supported source, collection, date, and filename")

    if match.group("group_id") != _GROUP_ID:
        raise ValueError(f"Raw writes are restricted to group_id={_GROUP_ID}")

    try:
        date.fromisoformat(match.group("date"))
    except ValueError as error:
        raise ValueError("Raw key must contain a valid ISO date") from error

    if match.group("filename") not in _FILES_BY_SOURCE[match.group("source")]:
        raise ValueError("Filename is not valid for the raw source")


def _is_missing_object(error: ClientError) -> bool:
    error_code = error.response.get("Error", {}).get("Code")
    status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return error_code in _NOT_FOUND_CODES or status_code == 404


def _is_precondition_failed(error: ClientError) -> bool:
    error_code = error.response.get("Error", {}).get("Code")
    status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return error_code == "PreconditionFailed" or status_code == 412


def _compare_existing(
    s3_client: S3Client,
    *,
    bucket: str,
    key: str,
    body: bytes,
) -> bool:
    response = s3_client.get_object(Bucket=bucket, Key=key)
    body_stream = response["Body"]
    try:
        existing_body = body_stream.read()
    finally:
        body_stream.close()

    existing_hash = hashlib.sha256(existing_body).hexdigest()
    incoming_hash = hashlib.sha256(body).hexdigest()
    if existing_hash == incoming_hash:
        return False

    raise RawObjectConflictError(
        f"Raw key already exists with different content: {key} "
        f"(existing sha256={existing_hash}, incoming sha256={incoming_hash})"
    )


def put_raw_immutable(
    s3_client: S3Client,
    *,
    bucket: str,
    key: str,
    body: bytes,
) -> bool:
    """Create one immutable raw object; return False for identical existing bytes."""
    if not isinstance(body, bytes):
        raise TypeError("Raw response body must be bytes")
    _validate_raw_key(key)

    try:
        s3_client.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        if not _is_missing_object(error):
            raise

        try:
            s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=body,
                IfNoneMatch="*",
            )
        except ClientError as put_error:
            if not _is_precondition_failed(put_error):
                raise
            return _compare_existing(
                s3_client,
                bucket=bucket,
                key=key,
                body=body,
            )
        return True

    return _compare_existing(
        s3_client,
        bucket=bucket,
        key=key,
        body=body,
    )


def _read_ptax_value(body: bytes) -> list[object] | None:
    try:
        response = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(response, dict):
        return None
    value = response.get("value")
    return value if isinstance(value, list) else None


def replace_empty_ptax_if_corrected(
    s3_client: S3Client,
    *,
    bucket: str,
    key: str,
    body: bytes,
) -> PtaxCorrectionStatus:
    """Replace only an empty PTAX response with later bulletins at the same key."""
    if not isinstance(body, bytes):
        raise TypeError("PTAX response body must be bytes")

    _validate_raw_key(key)
    match = _PTAX_CORRECTION_KEY_PATTERN.fullmatch(key)
    if match is None:
        raise ValueError("PTAX correction is restricted to cotacao.json")
    date.fromisoformat(match.group("date"))

    new_value = _read_ptax_value(body)
    if new_value is None:
        raise ValueError("New PTAX response must contain a JSON value array")
    if not all(isinstance(bulletin, dict) for bulletin in new_value):
        raise ValueError("New PTAX response contains an invalid bulletin")

    try:
        head_response = s3_client.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        if _is_missing_object(error):
            return PtaxCorrectionStatus.OBJECT_MISSING
        raise

    etag = head_response.get("ETag")
    if not isinstance(etag, str) or not etag:
        raise RuntimeError("Cannot safely correct PTAX object without an ETag")

    existing_response = s3_client.get_object(Bucket=bucket, Key=key)
    body_stream = existing_response["Body"]
    try:
        existing_body = body_stream.read()
    finally:
        body_stream.close()

    if _read_ptax_value(existing_body) != []:
        return PtaxCorrectionStatus.OBJECT_NOT_EMPTY

    has_closing_bulletin = any(
        isinstance(bulletin.get("tipoBoletim"), str)
        and bulletin["tipoBoletim"].startswith("Fechamento")
        for bulletin in new_value
    )
    if not has_closing_bulletin:
        return PtaxCorrectionStatus.NO_CLOSING_BULLETIN

    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=body,
            IfMatch=etag,
        )
    except ClientError as error:
        if _is_precondition_failed(error):
            return PtaxCorrectionStatus.OBJECT_CHANGED
        raise

    old_hash = hashlib.sha256(existing_body).hexdigest()
    new_hash = hashlib.sha256(body).hexdigest()
    LOGGER.info(
        "PTAX raw correction key=%s old_sha256=%s new_sha256=%s",
        key,
        old_hash,
        new_hash,
    )
    return PtaxCorrectionStatus.CORRECTED
