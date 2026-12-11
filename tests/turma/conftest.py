"""Fixtures sintéticas da extensão turma (RNF-08): sem rede e sem credenciais."""

import io
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

BUCKET = "bucket-sintetico"

PRECO_DIARIO_SCHEMA = pa.schema(
    [
        ("data", pa.date32()),
        ("product_id", pa.int32()),
        ("group_id", pa.int32()),
        ("acabamento", pa.string()),
        ("market_price", pa.float64()),
        ("low_price", pa.float64()),
        ("mid_price", pa.float64()),
        ("high_price", pa.float64()),
        ("moeda", pa.string()),
        ("fonte", pa.string()),
        ("chave_raw", pa.string()),
    ]
)
PRODUTO_SCHEMA = pa.schema(
    [
        ("product_id", pa.int32()),
        ("group_id", pa.int32()),
        ("nome", pa.string()),
        ("tipo_produto", pa.string()),
        ("raridade", pa.string()),
        ("numero", pa.string()),
        ("image_url", pa.string()),
        ("url", pa.string()),
    ]
)
COLECAO_SCHEMA = pa.schema(
    [
        ("group_id", pa.int32()),
        ("nome", pa.string()),
        ("sigla", pa.string()),
        ("data_lancamento", pa.date32()),
        ("responsavel", pa.string()),
    ]
)


def parquet_bytes(table):
    output = io.BytesIO()
    pq.write_table(table, output)
    return output.getvalue()


class FakeTurmaS3:
    """S3 de mentira: lista com paginação, lê, grava e registra toda chamada."""

    def __init__(self, objects=None, page_size=1000):
        self.objects = dict(objects or {})
        self.page_size = page_size
        self.calls = []

    def list_objects_v2(self, *, Bucket, Prefix, ContinuationToken=None):
        self.calls.append(("list_objects_v2", Prefix))
        keys = sorted(
            key
            for bucket, key in self.objects
            if bucket == Bucket and key.startswith(Prefix)
        )
        start = int(ContinuationToken or 0)
        page = keys[start : start + self.page_size]
        end = start + self.page_size
        truncated = end < len(keys)
        response = {
            "Contents": [{"Key": key} for key in page],
            "IsTruncated": truncated,
        }
        if truncated:
            response["NextContinuationToken"] = str(end)
        return response

    def get_object(self, *, Bucket, Key):
        self.calls.append(("get_object", Key))
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, *, Bucket, Key, Body, **kwargs):
        self.calls.append(("put_object", Key))
        self.objects[(Bucket, Key)] = Body
        return {}

    def delete_object(self, *, Bucket, Key):
        self.calls.append(("delete_object", Key))
        self.objects.pop((Bucket, Key), None)
        return {}

    def calls_of(self, name):
        return [key for call, key in self.calls if call == name]


def _preco_rows(group_id, dates, products, moeda, extra_column):
    rows = []
    for day in dates:
        for product_id in products:
            row = {
                "data": day,
                "product_id": product_id,
                "group_id": group_id,
                "acabamento": "Normal",
                "market_price": 10.0 + product_id,
                "low_price": 9.0,
                "mid_price": 10.0,
                "high_price": 11.0,
                "moeda": moeda,
                "fonte": "tcgcsv",
                "chave_raw": f"raw/tcgcsv/group_id={group_id}/data={day}/precos.json",
            }
            if extra_column:
                row["cadastro_retroativo"] = False
            rows.append(row)
    return rows


def make_collection(
    group_id,
    dates,
    *,
    sigla=None,
    nome=None,
    products=(1, 2),
    moeda="USD",
    extra_column=False,
    drop_columns=(),
    with_colecao=True,
):
    """Objetos `{(bucket, chave): bytes}` da silver de uma coleção sintética."""
    dates = [date.fromisoformat(d) if isinstance(d, str) else d for d in dates]
    schema = PRECO_DIARIO_SCHEMA
    if extra_column:
        schema = schema.append(pa.field("cadastro_retroativo", pa.bool_()))
    rows = _preco_rows(group_id, dates, products, moeda, extra_column)
    objects = {}
    for day in dates:
        day_rows = [r for r in rows if r["data"] == day]
        table = pa.Table.from_pylist(day_rows, schema=schema)
        for column in drop_columns:
            table = table.drop_columns([column])
        key = (
            f"silver/preco_diario/group_id={group_id}/data={day}/"
            "preco_diario.parquet"
        )
        objects[(BUCKET, key)] = parquet_bytes(table)
    produtos = pa.Table.from_pylist(
        [
            {
                "product_id": p,
                "group_id": group_id,
                "nome": f"Carta {p}",
                "tipo_produto": "carta",
                "raridade": "Common",
                "numero": str(p),
                "image_url": f"https://img.exemplo/{group_id}/{p}.jpg",
                "url": f"https://loja.exemplo/{group_id}/{p}",
            }
            for p in products
        ],
        schema=PRODUTO_SCHEMA,
    )
    objects[
        (BUCKET, f"silver/produto/group_id={group_id}/produto.parquet")
    ] = parquet_bytes(produtos)
    if with_colecao:
        colecao = pa.Table.from_pylist(
            [
                {
                    "group_id": group_id,
                    "nome": nome or f"Colecao {group_id}",
                    "sigla": sigla or f"S{group_id}",
                    "data_lancamento": date(2026, 1, 1),
                    "responsavel": "Sintetico",
                }
            ],
            schema=COLECAO_SCHEMA,
        )
        objects[
            (BUCKET, f"silver/colecao/group_id={group_id}/colecao.parquet")
        ] = parquet_bytes(colecao)
    return objects


def collection_valida(group_id, dates=("2026-12-07", "2026-12-08", "2026-12-09"), **kw):
    return make_collection(group_id, dates, **kw)


def collection_com_coluna_extra(group_id, dates=("2026-12-07", "2026-12-08")):
    return make_collection(group_id, dates, extra_column=True)


def collection_sem_market_price(group_id, dates=("2026-12-07", "2026-12-08")):
    return make_collection(group_id, dates, drop_columns=("market_price",))


def collection_com_moeda_brl(group_id, dates=("2026-12-07", "2026-12-08")):
    return make_collection(group_id, dates, moeda="BRL")


def collection_com_poucas_datas(group_id, dates=("2026-12-07",)):
    return make_collection(group_id, dates)


def merge(*parts):
    merged = {}
    for part in parts:
        merged.update(part)
    return merged


@pytest.fixture
def fake_s3_factory():
    def factory(*parts, page_size=1000):
        return FakeTurmaS3(merge(*parts), page_size=page_size)

    return factory
