"""Leitura somente leitura da silver dos pares da turma (ADR-010)."""

import io
import logging
import re
from dataclasses import dataclass, field
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq

from tcg_pipeline.silver import (
    _COLECAO_SCHEMA,
    _PRECO_DIARIO_SCHEMA,
    _PRODUTO_SCHEMA,
)

LOGGER = logging.getLogger(__name__)
MOTIVO_POUCAS_DATAS = "menos de 2 datas na janela"
MOTIVO_SCHEMA = "schema fora do contrato"
MOTIVO_MOEDA = "moeda diferente de USD"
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


def _raise_listing_failure(error: Exception):
    # Só o tipo do erro: a mensagem original pode trazer endpoint e chaves,
    # e `from None` evita que o encadeamento a exponha em logs.
    raise TurmaReadError(
        f"falha ao listar o bucket ({type(error).__name__})"
    ) from None


def list_universe(s3, bucket: str) -> dict[int, list[date]]:
    """Coleções com `silver/preco_diario` e suas datas, sem baixar arquivo."""
    universe: dict[int, set[date]] = {}
    try:
        for key in _list_keys(s3, bucket, PRECO_DIARIO_PREFIX):
            match = _PRECO_KEY.match(key)
            if match is None:
                continue
            universe.setdefault(int(match["group"]), set()).add(
                date.fromisoformat(match["data"])
            )
    except Exception as error:
        _raise_listing_failure(error)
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


class TurmaReadError(RuntimeError):
    """Falha que impede a fase da turma (por exemplo, sem partições próprias)."""


@dataclass(frozen=True)
class Window:
    start: date
    end: date


@dataclass(frozen=True)
class Exclusion:
    group_id: int
    motivo: str


@dataclass(frozen=True)
class CollectionDays:
    dates: tuple[date, ...]

    @property
    def first_day(self) -> date:
        return self.dates[0]

    @property
    def last_day(self) -> date:
        return self.dates[-1]


def compute_window(universe, own_group_id: int = 24587) -> Window:
    """Início = primeira data da própria coleção; fim = maior data do universo."""
    own_dates = universe.get(own_group_id)
    if not own_dates:
        LOGGER.error(
            "Janela da turma indisponível: a coleção %s não tem partições "
            "em silver/preco_diario.",
            own_group_id,
        )
        raise TurmaReadError(
            f"coleção {own_group_id} sem partições em silver/preco_diario"
        )
    end = max(max(days) for days in universe.values() if days)
    return Window(start=min(own_dates), end=end)


def select_collections(universe, window: Window):
    """Separa as coleções com 2 ou mais datas na janela das excluídas."""
    included: dict[int, CollectionDays] = {}
    exclusions: list[Exclusion] = []
    for group_id, days in sorted(universe.items()):
        inside = tuple(sorted(d for d in days if window.start <= d <= window.end))
        if len(inside) < 2:
            exclusions.append(Exclusion(group_id, MOTIVO_POUCAS_DATAS))
        else:
            included[group_id] = CollectionDays(dates=inside)
    return included, exclusions


@dataclass(frozen=True)
class PeerData:
    group_id: int
    preco_diario: pa.Table
    produto: pa.Table
    colecao: pa.Table
    # chave do Parquet lido de cada data, para a coluna chave_silver
    chaves_silver: dict[date, str] = field(default_factory=dict)


class _SchemaError(Exception):
    pass


def _contract_table(body: bytes, schema: pa.Schema) -> pa.Table:
    """Seleciona as colunas do contrato; ausente ou de outro tipo é erro."""
    table = pq.read_table(io.BytesIO(body))
    for field in schema:
        if field.name not in table.schema.names:
            raise _SchemaError(field.name)
        if table.schema.field(field.name).type != field.type:
            raise _SchemaError(field.name)
    return table.select(schema.names)


def _read_table(s3, bucket: str, key: str, schema: pa.Schema) -> pa.Table:
    body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    return _contract_table(body, schema)


def read_peer(s3, bucket: str, group_id: int, window: Window):
    """Lê uma coleção dos pares (só listar e ler) ou devolve a exclusão."""
    try:
        return _read_peer(s3, bucket, group_id, window)
    except _SchemaError:
        return Exclusion(group_id, MOTIVO_SCHEMA)
    except Exception as exc:
        # Só o tipo do erro: a mensagem pode trazer endpoint e chaves.
        LOGGER.warning(
            "Leitura da coleção %s falhou (%s).", group_id, type(exc).__name__
        )
        return Exclusion(group_id, f"erro de leitura ({type(exc).__name__})")


def _read_peer(s3, bucket: str, group_id: int, window: Window):
    prefix = f"silver/preco_diario/group_id={group_id}/"
    partitions = []
    for key in _list_keys(s3, bucket, prefix):
        match = _PRECO_KEY.match(key)
        if match is None:
            continue
        day = date.fromisoformat(match["data"])
        if window.start <= day <= window.end:
            partitions.append(key)
    if len(set(partitions)) < 2:
        return Exclusion(group_id, MOTIVO_POUCAS_DATAS)

    partitions = sorted(set(partitions))
    chaves = {
        date.fromisoformat(_PRECO_KEY.match(key)["data"]): key for key in partitions
    }
    preco = pa.concat_tables(
        [_read_table(s3, bucket, key, _PRECO_DIARIO_SCHEMA) for key in partitions]
    )
    if any(moeda != "USD" for moeda in preco.column("moeda").to_pylist()):
        return Exclusion(group_id, MOTIVO_MOEDA)

    produto_keys = list(_list_keys(s3, bucket, f"silver/produto/group_id={group_id}/"))
    if not produto_keys:
        raise _SchemaError("produto")
    produto = _read_table(s3, bucket, produto_keys[0], _PRODUTO_SCHEMA)

    colecao_keys = list(_list_keys(s3, bucket, f"silver/colecao/group_id={group_id}/"))
    if colecao_keys:
        colecao = _read_table(s3, bucket, colecao_keys[0], _COLECAO_SCHEMA)
    else:
        colecao = _COLECAO_SCHEMA.empty_table()
    return PeerData(group_id, preco, produto, colecao, chaves)
