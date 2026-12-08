import io
from collections import Counter
from datetime import date, datetime

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.tcg_pipeline import gold
from src.tcg_pipeline.gold import build_gold


BUCKET = "test-bucket"
SILVER_COLLECTION_KEY = "silver/colecao/group_id=24587/colecao.parquet"
SILVER_PRODUCT_KEY = "silver/produto/group_id=24587/produto.parquet"
SILVER_EXCHANGE_KEY = "silver/cambio_diario/group_id=24587/cambio.parquet"
SILVER_CDI_KEY = "silver/cdi_diario/group_id=24587/cdi.parquet"


def _parquet_bytes(rows, schema):
    output = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), output)
    return output.getvalue()


class FakeS3Client:
    def __init__(self, objects):
        self.objects = dict(objects)
        self.read_keys = []
        self.listed_prefixes = []
        self.put_keys = []

    def list_objects_v2(
        self,
        *,
        Bucket,
        Prefix,
        ContinuationToken=None,
    ):
        assert Bucket == BUCKET
        assert ContinuationToken is None
        self.listed_prefixes.append(Prefix)
        keys = sorted(
            key
            for bucket, key in self.objects
            if bucket == Bucket and key.startswith(Prefix)
        )
        return {
            "Contents": [{"Key": key} for key in keys],
            "IsTruncated": False,
        }

    def get_object(self, *, Bucket, Key):
        self.read_keys.append(Key)
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, *, Bucket, Key, Body):
        assert Bucket == BUCKET
        assert isinstance(Body, bytes)
        self.put_keys.append(Key)
        self.objects[(Bucket, Key)] = Body
        return {}


def _silver_objects():
    collection_schema = pa.schema(
        [
            ("group_id", pa.int64()),
            ("nome", pa.string()),
            ("sigla", pa.string()),
            ("data_lancamento", pa.date32()),
            ("responsavel", pa.string()),
        ]
    )
    product_schema = pa.schema(
        [
            ("product_id", pa.int64()),
            ("group_id", pa.int64()),
            ("nome", pa.string()),
            ("tipo_produto", pa.string()),
            ("raridade", pa.string()),
            ("numero", pa.string()),
            ("image_url", pa.string()),
            ("url", pa.string()),
        ]
    )
    price_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("product_id", pa.int64()),
            ("group_id", pa.int64()),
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
    exchange_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("cotacao_compra", pa.float64()),
            ("cotacao_venda", pa.float64()),
            ("data_hora_cotacao", pa.timestamp("us")),
            ("boletim", pa.string()),
            ("chave_raw", pa.string()),
        ]
    )
    cdi_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("taxa_dia", pa.float64()),
            ("chave_raw", pa.string()),
        ]
    )
    collection = [
        {
            "group_id": 24587,
            "nome": "ME03: Perfect Order",
            "sigla": "POR",
            "data_lancamento": date(2026, 3, 27),
            "responsavel": "Turma",
        }
    ]
    products = [
        {
            "product_id": 101,
            "group_id": 24587,
            "nome": "Example card",
            "tipo_produto": "carta",
            "raridade": "Double Rare",
            "numero": "001/159",
            "image_url": "https://example.invalid/101.jpg",
            "url": "https://example.invalid/101",
        },
        {
            "product_id": 102,
            "group_id": 24587,
            "nome": "Example Booster Box",
            "tipo_produto": "selado",
            "raridade": None,
            "numero": None,
            "image_url": "https://example.invalid/102.jpg",
            "url": "https://example.invalid/102",
        },
    ]
    prices_by_date = {
        date(2026, 12, 3): [
            {
                "data": date(2026, 12, 3),
                "product_id": 101,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": 2.0,
                "low_price": 1.5,
                "mid_price": 1.75,
                "high_price": 2.25,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-03.json",
            }
        ],
        date(2026, 12, 4): [
            {
                "data": date(2026, 12, 4),
                "product_id": 101,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": 10.0,
                "low_price": 9.0,
                "mid_price": 9.5,
                "high_price": 11.0,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-04.json",
            }
        ],
        date(2026, 12, 5): [
            {
                "data": date(2026, 12, 5),
                "product_id": 101,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": 11.0,
                "low_price": 10.0,
                "mid_price": 10.5,
                "high_price": 12.0,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-05.json",
            }
        ],
        date(2026, 12, 7): [
            {
                "data": date(2026, 12, 7),
                "product_id": 101,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": 12.0,
                "low_price": 11.0,
                "mid_price": 11.5,
                "high_price": 13.0,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-07.json",
            },
            {
                "data": date(2026, 12, 7),
                "product_id": 102,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": None,
                "low_price": None,
                "mid_price": None,
                "high_price": None,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-07.json",
            },
        ],
        date(2026, 12, 25): [
            {
                "data": date(2026, 12, 25),
                "product_id": 101,
                "group_id": 24587,
                "acabamento": "Normal",
                "market_price": 14.0,
                "low_price": 13.0,
                "mid_price": 13.5,
                "high_price": 15.0,
                "moeda": "USD",
                "fonte": "tcgcsv",
                "chave_raw": "raw/prices/2026-12-25.json",
            }
        ],
    }
    exchanges = [
        {
            "data": date(2026, 12, 4),
            "cotacao_compra": 4.9,
            "cotacao_venda": 5.0,
            "data_hora_cotacao": datetime(2026, 12, 4, 17, 0),
            "boletim": "Fechamento",
            "chave_raw": "raw/ptax/2026-12-04.json",
        },
        {
            "data": date(2026, 12, 7),
            "cotacao_compra": 5.4,
            "cotacao_venda": 5.5,
            "data_hora_cotacao": datetime(2026, 12, 7, 10, 0),
            "boletim": "Abertura",
            "chave_raw": "raw/ptax/2026-12-07.json",
        },
        {
            "data": date(2026, 12, 7),
            "cotacao_compra": 5.9,
            "cotacao_venda": 6.0,
            "data_hora_cotacao": datetime(2026, 12, 7, 17, 0),
            "boletim": "Fechamento",
            "chave_raw": "raw/ptax/2026-12-07.json",
        },
    ]
    cdi = [
        {
            "data": date(2026, 12, 5),
            "taxa_dia": 0.05,
            "chave_raw": "raw/cdi/2026-12-05.json",
        }
    ]
    objects = {
        (BUCKET, SILVER_COLLECTION_KEY): _parquet_bytes(
            collection,
            collection_schema,
        ),
        (BUCKET, SILVER_PRODUCT_KEY): _parquet_bytes(products, product_schema),
        (BUCKET, SILVER_EXCHANGE_KEY): _parquet_bytes(
            exchanges,
            exchange_schema,
        ),
        (BUCKET, SILVER_CDI_KEY): _parquet_bytes(cdi, cdi_schema),
    }
    for price_date, rows in prices_by_date.items():
        key = (
            "silver/preco_diario/group_id=24587/"
            f"data={price_date.isoformat()}/preco.parquet"
        )
        objects[(BUCKET, key)] = _parquet_bytes(rows, price_schema)
    return objects


def _built_gold():
    client = FakeS3Client(_silver_objects())
    return build_gold(client, bucket=BUCKET), client


def _assert_unique(table, columns):
    rows = table.select(columns).to_pylist()
    keys = [tuple(row[column] for column in columns) for row in rows]
    assert len(keys) == len(set(keys))


def test_esquema_gold_tem_seis_tabelas_com_graos_unicos():
    tables, _ = _built_gold()

    assert set(tables) == {
        "fato_preco_diario",
        "fato_cambio_diario",
        "dim_produto",
        "dim_colecao",
        "dim_data",
        "dim_acabamento",
    }
    assert tables["fato_preco_diario"].schema == pa.schema(
        [
            ("data", pa.date32()),
            ("product_id", pa.int64()),
            ("group_id", pa.int64()),
            ("acabamento", pa.string()),
            ("market_price_usd", pa.float64()),
            ("low_price_usd", pa.float64()),
            ("mid_price_usd", pa.float64()),
            ("high_price_usd", pa.float64()),
            ("market_price_brl", pa.float64()),
            ("cotacao_aplicada", pa.float64()),
            ("data_ptax", pa.date32()),
            ("chave_raw", pa.string()),
        ]
    )
    assert tables["fato_cambio_diario"].schema == pa.schema(
        [
            ("data", pa.date32()),
            ("cotacao_compra", pa.float64()),
            ("cotacao_venda", pa.float64()),
            ("data_ptax", pa.date32()),
            ("data_hora_cotacao", pa.timestamp("us")),
            ("taxa_cdi", pa.float64()),
            ("chave_ptax_raw", pa.string()),
            ("chave_cdi_raw", pa.string()),
        ]
    )
    assert tables["dim_produto"].schema.names == [
        "group_id",
        "product_id",
        "nome",
        "tipo_produto",
        "raridade",
        "numero",
        "image_url",
        "url",
        "categoria_selado",
    ]
    assert tables["dim_produto"].schema == pa.schema(
        [
            ("group_id", pa.int64()),
            ("product_id", pa.int64()),
            ("nome", pa.string()),
            ("tipo_produto", pa.string()),
            ("raridade", pa.string()),
            ("numero", pa.string()),
            ("image_url", pa.string()),
            ("url", pa.string()),
            ("categoria_selado", pa.string()),
        ]
    )
    assert tables["dim_colecao"].schema.names == [
        "group_id",
        "nome",
        "sigla",
        "data_lancamento",
        "responsavel",
        "serie",
    ]
    assert tables["dim_colecao"].schema == pa.schema(
        [
            ("group_id", pa.int64()),
            ("nome", pa.string()),
            ("sigla", pa.string()),
            ("data_lancamento", pa.date32()),
            ("responsavel", pa.string()),
            ("serie", pa.string()),
        ]
    )
    assert tables["dim_data"].schema.names == [
        "data",
        "dia_semana",
        "semana",
        "mes",
    ]
    assert tables["dim_data"].schema == pa.schema(
        [
            ("data", pa.date32()),
            ("dia_semana", pa.int16()),
            ("semana", pa.int16()),
            ("mes", pa.int16()),
        ]
    )
    assert tables["dim_acabamento"].schema.names == ["acabamento"]
    assert tables["dim_acabamento"].schema == pa.schema(
        [("acabamento", pa.string())]
    )
    assert tables["dim_produto"].num_rows == 2
    assert tables["dim_colecao"].num_rows == 1
    assert tables["dim_acabamento"].num_rows == 1
    assert tables["fato_preco_diario"].num_rows == 6
    for table_name, columns in (
        (
            "fato_preco_diario",
            ("data", "group_id", "product_id", "acabamento"),
        ),
        ("fato_cambio_diario", ("data",)),
        ("dim_produto", ("group_id", "product_id")),
        ("dim_colecao", ("group_id",)),
        ("dim_data", ("data",)),
        ("dim_acabamento", ("acabamento",)),
    ):
        _assert_unique(tables[table_name], columns)


def test_conversao_asof_usa_fechamento_mais_recente_e_preserva_nulos():
    tables, _ = _built_gold()
    prices = {
        row["data"]: row
        for row in tables["fato_preco_diario"].to_pylist()
        if row["product_id"] == 101
    }

    assert prices[date(2026, 12, 3)]["cotacao_aplicada"] is None
    assert prices[date(2026, 12, 3)]["market_price_brl"] is None
    assert prices[date(2026, 12, 4)]["cotacao_aplicada"] == 5.0
    assert prices[date(2026, 12, 4)]["market_price_brl"] == 50.0
    assert prices[date(2026, 12, 5)]["cotacao_aplicada"] == 5.0
    assert prices[date(2026, 12, 5)]["data_ptax"] == date(2026, 12, 4)
    assert prices[date(2026, 12, 5)]["market_price_brl"] == 55.0
    assert prices[date(2026, 12, 7)]["cotacao_aplicada"] == 6.0
    assert prices[date(2026, 12, 7)]["market_price_brl"] == 72.0
    null_price = next(
        row
        for row in tables["fato_preco_diario"].to_pylist()
        if row["product_id"] == 102
    )
    assert null_price["market_price_usd"] is None
    assert null_price["market_price_brl"] is None


def test_asof_join_matches_current_conversion_for_business_weekend_holiday_and_nulls():
    objects = _silver_objects()
    tables = build_gold(FakeS3Client(objects), bucket=BUCKET)
    legacy_rows = tables["fato_preco_diario"].to_pylist()
    price_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("product_id", pa.int64()),
            ("acabamento", pa.string()),
            ("market_price_usd", pa.float64()),
        ]
    )
    prices = pa.Table.from_pylist(
        [
            {
                "data": row["data"],
                "product_id": row["product_id"],
                "acabamento": row["acabamento"],
                "market_price_usd": row["market_price_usd"],
            }
            for row in legacy_rows
        ],
        schema=price_schema,
    )
    silver_quotes = pq.read_table(
        pa.BufferReader(objects[(BUCKET, SILVER_EXCHANGE_KEY)])
    ).to_pylist()
    closing_quotes = [
        {
            "data": row["data"],
            "cotacao_venda": row["cotacao_venda"],
        }
        for row in silver_quotes
        if row["boletim"].startswith("Fechamento")
    ]
    quote_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("cotacao_venda", pa.float64()),
        ]
    )
    quotes = pa.Table.from_pylist(closing_quotes, schema=quote_schema)

    connection = duckdb.connect(":memory:")
    try:
        connection.register("prices", prices)
        connection.register("closing_quotes", quotes)
        asof_rows = connection.execute(
            """
            SELECT
                p.data,
                p.product_id,
                p.acabamento,
                p.market_price_usd,
                q.cotacao_venda,
                q.data AS data_ptax,
                CASE
                    WHEN p.market_price_usd IS NOT NULL
                         AND q.cotacao_venda IS NOT NULL
                    THEN p.market_price_usd * q.cotacao_venda
                    ELSE NULL
                END AS market_price_brl
            FROM prices AS p
            ASOF LEFT JOIN closing_quotes AS q
                ON p.data >= q.data
            ORDER BY p.data, p.product_id, p.acabamento
            """
        ).fetchall()
    finally:
        connection.close()

    legacy_result = [
        (
            row["data"],
            row["product_id"],
            row["acabamento"],
            row["market_price_usd"],
            row["cotacao_aplicada"],
            row["data_ptax"],
            row["market_price_brl"],
        )
        for row in legacy_rows
    ]
    assert asof_rows == legacy_result

    results_by_date = {
        row[0]: row
        for row in asof_rows
        if row[1] == 101
    }
    assert results_by_date[date(2026, 12, 3)][4:7] == (None, None, None)
    assert results_by_date[date(2026, 12, 4)][4:7] == (
        5.0,
        date(2026, 12, 4),
        50.0,
    )
    assert results_by_date[date(2026, 12, 5)][4:7] == (
        5.0,
        date(2026, 12, 4),
        55.0,
    )
    assert results_by_date[date(2026, 12, 25)][4:7] == (
        6.0,
        date(2026, 12, 7),
        84.0,
    )
    null_price = next(row for row in asof_rows if row[1] == 102)
    assert null_price[3] is None
    assert null_price[6] is None


def test_rastreabilidade_preserva_chaves_datas_e_cdi_zero_sem_taxa():
    tables, client = _built_gold()
    fact_price = {
        row["data"]: row
        for row in tables["fato_preco_diario"].to_pylist()
        if row["product_id"] == 101
    }
    fact_exchange = {
        row["data"]: row
        for row in tables["fato_cambio_diario"].to_pylist()
    }

    assert fact_price[date(2026, 12, 5)]["chave_raw"] == (
        "raw/prices/2026-12-05.json"
    )
    assert fact_price[date(2026, 12, 5)]["data_ptax"] == date(2026, 12, 4)
    assert fact_exchange[date(2026, 12, 5)]["chave_ptax_raw"] == (
        "raw/ptax/2026-12-04.json"
    )
    assert fact_exchange[date(2026, 12, 5)]["chave_cdi_raw"] == (
        "raw/cdi/2026-12-05.json"
    )
    assert fact_exchange[date(2026, 12, 5)]["taxa_cdi"] == 0.05
    assert fact_exchange[date(2026, 12, 6)]["taxa_cdi"] == 0.0
    assert fact_exchange[date(2026, 12, 6)]["data_ptax"] == date(2026, 12, 4)
    assert all(key.startswith("silver/") for key in client.read_keys)
    assert client.listed_prefixes == ["silver/preco_diario/group_id=24587/"]
    assert tables["dim_produto"].to_pylist()[1]["categoria_selado"] == (
        "Booster Box"
    )
    assert tables["dim_colecao"].to_pylist()[0]["serie"] == "Mega Evolution"


def test_persist_gold_grava_seis_parquets_e_gera_duckdb_deles(tmp_path):
    objects = _silver_objects()
    tables = build_gold(FakeS3Client(objects), bucket=BUCKET)
    client = FakeS3Client(objects)
    expected_keys = {
        f"gold/group_id=24587/{table_name}.parquet"
        for table_name in tables
    }
    for key in expected_keys:
        client.objects[(BUCKET, key)] = b"old-derived-parquet"

    database_path = tmp_path / "gold.duckdb"
    written_keys = gold.persist_gold(
        client,
        tables,
        bucket=BUCKET,
        duckdb_path=database_path,
    )

    assert set(written_keys) == expected_keys
    assert set(client.put_keys) == expected_keys
    assert len(client.put_keys) == len(tables)
    parquet_tables = {}
    for table_name, table in tables.items():
        key = f"gold/group_id=24587/{table_name}.parquet"
        parquet_table = pq.read_table(
            pa.BufferReader(client.objects[(BUCKET, key)])
        )
        assert parquet_table.equals(table)
        parquet_tables[table_name] = parquet_table

    connection = duckdb.connect(str(database_path), read_only=True)
    try:
        table_names = {
            row[0] for row in connection.execute("SHOW TABLES").fetchall()
        }
        assert table_names == set(tables)
        for table_name, parquet_table in parquet_tables.items():
            columns = parquet_table.column_names
            expected_rows = Counter(
                tuple(row[column] for column in columns)
                for row in parquet_table.to_pylist()
            )
            actual_rows = Counter(
                connection.execute(f'SELECT * FROM "{table_name}"').fetchall()
            )
            assert actual_rows == expected_rows
    finally:
        connection.close()
    assert not list(tmp_path.glob("tcg-gold-*.parquet"))


def test_persist_gold_removes_temporary_parquets_if_duckdb_creation_fails(
    tmp_path,
    monkeypatch,
):
    objects = _silver_objects()
    tables = build_gold(FakeS3Client(objects), bucket=BUCKET)
    client = FakeS3Client(objects)
    monkeypatch.setattr(gold.tempfile, "tempdir", str(tmp_path))

    def fail_connect(database_path):
        assert database_path == str(tmp_path / "gold.duckdb")
        assert len(list(tmp_path.glob("tcg-gold-*.parquet"))) == len(tables)
        raise RuntimeError("simulated DuckDB failure")

    monkeypatch.setattr(gold.duckdb, "connect", fail_connect)
    with pytest.raises(RuntimeError, match="simulated DuckDB failure"):
        gold.persist_gold(
            client,
            tables,
            bucket=BUCKET,
            duckdb_path=tmp_path / "gold.duckdb",
        )

    assert not list(tmp_path.iterdir())
