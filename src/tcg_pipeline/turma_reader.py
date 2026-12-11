"""Leitura somente leitura da silver dos pares da turma (ADR-010)."""

import io
import logging
import re
from dataclasses import dataclass
from datetime import date

import pyarrow.parquet as pq

LOGGER = logging.getLogger(__name__)
MOTIVO_POUCAS_DATAS = "menos de 2 datas na janela"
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
