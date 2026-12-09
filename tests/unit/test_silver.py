import io
import json
import logging
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from src.tcg_pipeline.silver import build_silver


BUCKET = "test-bucket"
DATES = ("2026-12-06", "2026-12-07")
PTAX_FIXTURE_PATH = (
    Path(__file__).parents[1] / "fixtures" / "ptax_2026-12-07.json"
)


def _json_bytes(payload):
    return json.dumps(payload).encode("utf-8")


def _group(name):
    return {
        "groupId": 24587,
        "name": name,
        "abbreviation": "POR",
        "publishedOn": "2026-03-27T00:00:00",
    }


def _product(product_id, name, extended_data):
    return {
        "productId": product_id,
        "groupId": 24587,
        "name": name,
        "imageUrl": f"https://example.invalid/{product_id}.jpg",
        "url": f"https://example.invalid/{product_id}",
        "extendedData": extended_data,
    }


def _ptax_record(tipo_boletim):
    return {
        "dataHoraCotacao": "2026-12-07T17:00:00-03:00",
        "cotacaoCompra": 5.8,
        "cotacaoVenda": 5.9,
        "tipoBoletim": tipo_boletim,
    }


class FakeS3Client:
    def __init__(self, objects):
        self.objects = dict(objects)
        self.listed_prefixes = []
        self.read_keys = []
        self.put_keys = []

    def list_objects_v2(self, *, Bucket, Prefix, ContinuationToken=None):
        assert Bucket == BUCKET
        self.listed_prefixes.append(Prefix)
        keys = sorted(
            key
            for bucket, key in self.objects
            if bucket == Bucket and key.startswith(Prefix)
        )
        return {"Contents": [{"Key": key} for key in keys], "IsTruncated": False}

    def get_object(self, *, Bucket, Key):
        self.read_keys.append(Key)
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch=None):
        self.put_keys.append(Key)
        if IfNoneMatch == "*" and (Bucket, Key) in self.objects:
            raise AssertionError("Conditional create must not overwrite")
        self.objects[(Bucket, Key)] = Body


def _raw_objects():
    objects = {}
    groups_old = {
        "results": [_group("Old collection name")],
    }
    groups_latest = {
        "results": [
            {"groupId": 1, "name": "Other group"},
            _group("ME03: Perfect Order"),
        ],
    }
    products_old = {
        "results": [
            _product(1, "Old card name", [{"name": "Number", "value": "1/2"}])
        ],
    }
    invalid_product = _product(
        "bad-id",
        "Invalid product",
        [{"name": "Number", "value": "3/4"}],
    )
    products_latest = {
        "results": [
            _product(
                1,
                "Latest card name",
                [
                    {"name": "Number", "value": "001/159"},
                    {"name": "Rarity", "value": "Double Rare"},
                ],
            ),
            _product(2, "Booster Box", []),
            _product(
                3,
                "Code Card",
                [{"name": "Rarity", "value": "Code Card"}],
            ),
            invalid_product,
        ],
    }
    prices = {
        "2026-12-06": {
            "results": [
                {
                    "productId": 1,
                    "subTypeName": "Normal",
                    "lowPrice": 5,
                    "midPrice": 5.5,
                    "highPrice": 6,
                    "marketPrice": 5,
                },
                {
                    "productId": 2,
                    "subTypeName": "Normal",
                    "lowPrice": None,
                    "midPrice": None,
                    "highPrice": None,
                    "marketPrice": None,
                },
            ],
        },
        "2026-12-07": {
            "results": [
                {
                    "productId": 1,
                    "subTypeName": "Holofoil",
                    "lowPrice": 7,
                    "midPrice": 8,
                    "highPrice": 9,
                    "marketPrice": 8,
                },
            ],
        },
    }
    ptax = {
        "2026-12-06": {"value": [_ptax_record("Abertura")]},
        "2026-12-07": json.loads(PTAX_FIXTURE_PATH.read_text(encoding="utf-8")),
    }
    cdi = {
        "2026-12-06": [
            {"data": "04/12/2026", "valor": "0.05"},
            {"data": "05/12/2026", "valor": "0.06"},
        ],
        "2026-12-07": [
            {"data": "04/12/2026", "valor": "0.051"},
            {"data": "07/12/2026", "valor": "0.07"},
        ],
    }

    for collection_date in DATES:
        day = collection_date
        objects[
            (
                BUCKET,
                f"raw/tcgplayer/group_id=24587/data={day}/groups.json",
            )
        ] = _json_bytes(groups_old if day == DATES[0] else groups_latest)
        objects[
            (
                BUCKET,
                f"raw/tcgplayer/group_id=24587/data={day}/products.json",
            )
        ] = _json_bytes(products_old if day == DATES[0] else products_latest)
        objects[
            (
                BUCKET,
                f"raw/tcgplayer/group_id=24587/data={day}/prices.json",
            )
        ] = _json_bytes(prices[day])
        objects[
            (
                BUCKET,
                f"raw/bcb_ptax/group_id=24587/data={day}/cotacao.json",
            )
        ] = _json_bytes(ptax[day])
        objects[
            (
                BUCKET,
                f"raw/bcb_cdi/group_id=24587/data={day}/cdi.json",
            )
        ] = _json_bytes(cdi[day])
    return objects, invalid_product


def _read_parquet(client, key):
    return pq.read_table(pa.BufferReader(client.objects[(BUCKET, key)]))


def test_build_silver_from_raw_writes_contract_paths_and_schemas(caplog):
    raw_objects, invalid_product = _raw_objects()
    client = FakeS3Client(raw_objects)

    with caplog.at_level(
        logging.INFO, logger="src.tcg_pipeline.quarantine"
    ):
        output_keys = build_silver(
            client,
            bucket=BUCKET,
            responsavel="Turma",
        )

    collection_key = "silver/colecao/group_id=24587/colecao.parquet"
    product_key = "silver/produto/group_id=24587/produto.parquet"
    exchange_key = "silver/cambio_diario/group_id=24587/cambio.parquet"
    cdi_key = "silver/cdi_diario/group_id=24587/cdi.parquet"
    expected_price_keys = {
        f"silver/preco_diario/group_id=24587/data={day}/preco.parquet"
        for day in DATES
    }
    assert set(output_keys) == {
        collection_key,
        product_key,
        exchange_key,
        cdi_key,
        *expected_price_keys,
    }
    assert all(prefix.startswith("raw/") for prefix in client.listed_prefixes)
    assert all(key.startswith("raw/") for key in client.read_keys)

    collection = _read_parquet(client, collection_key)
    assert collection.schema == pa.schema(
        [
            ("group_id", pa.int32()),
            ("nome", pa.string()),
            ("sigla", pa.string()),
            ("data_lancamento", pa.date32()),
            ("responsavel", pa.string()),
        ]
    )
    assert collection.to_pylist() == [
        {
            "group_id": 24587,
            "nome": "ME03: Perfect Order",
            "sigla": "POR",
            "data_lancamento": date(2026, 3, 27),
            "responsavel": "Turma",
        }
    ]

    product_table = _read_parquet(client, product_key)
    assert product_table.schema == pa.schema(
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
    products = product_table.to_pylist()
    assert [product["nome"] for product in products] == [
        "Latest card name",
        "Booster Box",
        "Code Card",
    ]
    assert products[0]["tipo_produto"] == "carta"
    assert products[0]["numero"] == "001/159"
    assert products[0]["raridade"] == "Double Rare"
    assert products[1]["tipo_produto"] == "selado"
    assert products[1]["numero"] is None
    assert products[1]["raridade"] is None
    assert products[2]["tipo_produto"] == "carta"
    assert products[2]["numero"] is None
    assert products[2]["raridade"] == "Code Card"
    quarantined_keys = [
        key
        for bucket, key in client.objects
        if bucket == BUCKET and key.startswith("quarentena/produto/")
    ]
    assert len(quarantined_keys) == 1
    quarantine = json.loads(client.objects[(BUCKET, quarantined_keys[0])])
    assert quarantine["record"] == invalid_product
    assert "bad-id" not in quarantine["reason"]

    first_day_prices = _read_parquet(
        client,
        f"silver/preco_diario/group_id=24587/data={DATES[0]}/preco.parquet",
    )
    assert first_day_prices.schema == pa.schema(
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
    first_price, missing_price = first_day_prices.to_pylist()
    assert first_price["market_price"] == 5.0
    assert first_price["low_price"] == 5.0
    assert first_price["moeda"] == "USD"
    assert first_price["fonte"] == "tcgcsv"
    assert first_price["chave_raw"] == (
        f"raw/tcgplayer/group_id=24587/data={DATES[0]}/prices.json"
    )
    assert missing_price["market_price"] is None
    assert missing_price["low_price"] is None
    assert not any("data=2026-12-08/" in key for key in output_keys)

    exchange_table = _read_parquet(client, exchange_key)
    assert exchange_table.schema == pa.schema(
        [
            ("data", pa.date32()),
            ("cotacao_compra", pa.float64()),
            ("cotacao_venda", pa.float64()),
            ("data_hora_cotacao", pa.timestamp("us")),
            ("boletim", pa.string()),
            ("chave_raw", pa.string()),
        ]
    )
    exchanges = exchange_table.to_pylist()
    closing_bulletin = next(
        bulletin
        for bulletin in json.loads(
            PTAX_FIXTURE_PATH.read_text(encoding="utf-8")
        )["value"]
        if bulletin["tipoBoletim"].startswith("Fechamento")
    )
    assert len(exchanges) == 1
    assert exchanges[0]["data"] == date(2026, 12, 7)
    assert exchanges[0]["boletim"] == "Fechamento"
    assert exchanges[0]["cotacao_compra"] == closing_bulletin["cotacaoCompra"]
    assert exchanges[0]["cotacao_venda"] == closing_bulletin["cotacaoVenda"]
    assert exchanges[0]["chave_raw"].endswith("/cotacao.json")

    cdi_table = _read_parquet(client, cdi_key)
    assert cdi_table.schema == pa.schema(
        [
            ("data", pa.date32()),
            ("taxa_dia", pa.float64()),
            ("chave_raw", pa.string()),
        ]
    )
    cdi_rows = cdi_table.to_pylist()
    assert [(row["data"], row["taxa_dia"]) for row in cdi_rows] == [
        (date(2026, 12, 4), 0.051),
        (date(2026, 12, 5), 0.06),
        (date(2026, 12, 7), 0.07),
    ]
    assert "table=produto count=1" in caplog.text


def test_silver_arrow_schemas_match_documented_contract():
    raw_objects, _ = _raw_objects()
    client = FakeS3Client(raw_objects)
    build_silver(client, bucket=BUCKET, responsavel="Turma")

    contract = {
        "colecao": [
            ("group_id", pa.int32()),
            ("nome", pa.string()),
            ("sigla", pa.string()),
            ("data_lancamento", pa.date32()),
            ("responsavel", pa.string()),
        ],
        "produto": [
            ("product_id", pa.int32()),
            ("group_id", pa.int32()),
            ("nome", pa.string()),
            ("tipo_produto", pa.string()),
            ("raridade", pa.string()),
            ("numero", pa.string()),
            ("image_url", pa.string()),
            ("url", pa.string()),
        ],
        "preco_diario": [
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
        ],
        "cambio_diario": [
            ("data", pa.date32()),
            ("cotacao_compra", pa.float64()),
            ("cotacao_venda", pa.float64()),
            ("data_hora_cotacao", pa.timestamp("us")),
            ("boletim", pa.string()),
            ("chave_raw", pa.string()),
        ],
        "cdi_diario": [
            ("data", pa.date32()),
            ("taxa_dia", pa.float64()),
            ("chave_raw", pa.string()),
        ],
    }
    table_keys = {
        "colecao": "silver/colecao/group_id=24587/colecao.parquet",
        "produto": "silver/produto/group_id=24587/produto.parquet",
        "preco_diario": (
            f"silver/preco_diario/group_id=24587/data={DATES[0]}/preco.parquet"
        ),
        "cambio_diario": "silver/cambio_diario/group_id=24587/cambio.parquet",
        "cdi_diario": "silver/cdi_diario/group_id=24587/cdi.parquet",
    }

    for table_name, expected_columns in contract.items():
        actual_columns = list(_read_parquet(client, table_keys[table_name]).schema)
        actual_contract = [(field.name, field.type) for field in actual_columns]
        assert actual_contract == expected_columns, table_name
