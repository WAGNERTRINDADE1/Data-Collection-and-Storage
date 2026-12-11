"""Leitura somente leitura da silver dos pares da turma (ADR-010)."""

import io
import re
from datetime import date

import pyarrow.parquet as pq

PRECO_DIARIO_PREFIX = "silver/preco_diario/"
_PRECO_KEY = re.compile(
    r"^silver/preco_diario/group_id=(?P<group>\d+)/data=(?P<data>\d{4}-\d{2}-\d{2})/"
)


class ReadOnlyS3:
    """Adaptador que expõe só listar e ler; não existe método de escrita."""

    __slots__ = ("_client",)

    def __init__(self, client) -> None:
        self._client = client

    def list_objects_v2(self, **kwargs):
        return self._client.list_objects_v2(**kwargs)

    def get_object(self, **kwargs):
        return self._client.get_object(**kwargs)


def _list_keys(s3, bucket: str, prefix: str):
    token = None
    while True:
        kwargs = {"Bucket": bucket, "Prefix": prefix}
        if token:
            kwargs["ContinuationToken"] = token
        page = s3.list_objects_v2(**kwargs)
        for item in page.get("Contents", []):
            yield item["Key"]
        if not page.get("IsTruncated"):
            return
        token = page.get("NextContinuationToken")


def list_universe(s3, bucket: str) -> dict[int, list[date]]:
    """Coleções com `silver/preco_diario` e suas datas, sem baixar arquivo."""
    universe: dict[int, set[date]] = {}
    for key in _list_keys(s3, bucket, PRECO_DIARIO_PREFIX):
        match = _PRECO_KEY.match(key)
        if match is None:
            continue
        universe.setdefault(int(match["group"]), set()).add(
            date.fromisoformat(match["data"])
        )
    return {group: sorted(days) for group, days in sorted(universe.items())}


def read_colecao(s3, bucket: str, group_id: int) -> dict | None:
    """Primeira linha de `silver/colecao` do grupo, ou None se não existir."""
    prefix = f"silver/colecao/group_id={group_id}/"
    keys = list(_list_keys(s3, bucket, prefix))
    if not keys:
        return None
    body = s3.get_object(Bucket=bucket, Key=keys[0])["Body"].read()
    rows = pq.read_table(io.BytesIO(body)).to_pylist()
    return rows[0] if rows else None
