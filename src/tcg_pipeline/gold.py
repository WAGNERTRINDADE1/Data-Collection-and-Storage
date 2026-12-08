from bisect import bisect_right
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from pathlib import Path
import re
import tempfile
from typing import Protocol

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq


GROUP_ID = 24587

GOLD_TABLE_SCHEMAS = {
    "fato_preco_diario": pa.schema(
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
    ),
    "fato_cambio_diario": pa.schema(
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
    ),
    "dim_produto": pa.schema(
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
    ),
    "dim_colecao": pa.schema(
        [
            ("group_id", pa.int64()),
            ("nome", pa.string()),
            ("sigla", pa.string()),
            ("data_lancamento", pa.date32()),
            ("responsavel", pa.string()),
            ("serie", pa.string()),
        ]
    ),
    "dim_data": pa.schema(
        [
            ("data", pa.date32()),
            ("dia_semana", pa.int16()),
            ("semana", pa.int16()),
            ("mes", pa.int16()),
        ]
    ),
    "dim_acabamento": pa.schema([("acabamento", pa.string())]),
}

_SILVER_KEYS = {
    "colecao": "silver/colecao/group_id=24587/colecao.parquet",
    "produto": "silver/produto/group_id=24587/produto.parquet",
    "cambio_diario": "silver/cambio_diario/group_id=24587/cambio.parquet",
    "cdi_diario": "silver/cdi_diario/group_id=24587/cdi.parquet",
}
_SILVER_PRICE_PREFIX = "silver/preco_diario/group_id=24587/"
_SEALED_CATEGORIES = (
    "Elite Trainer Box",
    "Booster Bundle",
    "Booster Box",
    "Build & Battle",
    "Collection Box",
    "Blister",
    "Tin",
    "Deck",
    "Booster",
)


class GoldS3Client(Protocol):
    def list_objects_v2(
        self,
        *,
        Bucket: str,
        Prefix: str,
        ContinuationToken: str | None = None,
    ) -> Mapping[str, object]: ...

    def get_object(self, *, Bucket: str, Key: str) -> Mapping[str, object]: ...

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
    ) -> Mapping[str, object]: ...


def _list_price_keys(
    s3_client: GoldS3Client,
    *,
    bucket: str,
) -> list[str]:
    keys = []
    continuation_token = None
    seen_tokens = set()

    while True:
        arguments = {"Bucket": bucket, "Prefix": _SILVER_PRICE_PREFIX}
        if continuation_token is not None:
            arguments["ContinuationToken"] = continuation_token
        response = s3_client.list_objects_v2(**arguments)
        contents = response.get("Contents", [])
        if not isinstance(contents, list):
            raise ValueError("S3 list response has invalid Contents")

        for item in contents:
            if not isinstance(item, Mapping):
                raise ValueError("S3 list response contains an invalid object")
            key = item.get("Key")
            if not isinstance(key, str):
                raise ValueError("S3 list response contains an invalid key")
            if key.endswith("/preco.parquet"):
                keys.append(key)

        if not response.get("IsTruncated", False):
            break
        next_token = response.get("NextContinuationToken")
        if not isinstance(next_token, str) or next_token in seen_tokens:
            raise RuntimeError("S3 list response has an invalid continuation token")
        seen_tokens.add(next_token)
        continuation_token = next_token

    return sorted(set(keys))


def _read_parquet(
    s3_client: GoldS3Client,
    *,
    bucket: str,
    key: str,
) -> pa.Table:
    response = s3_client.get_object(Bucket=bucket, Key=key)
    body = response.get("Body")
    read = getattr(body, "read", None)
    if read is None:
        raise ValueError(f"S3 object has no readable body: {key}")
    try:
        content = read()
    finally:
        close = getattr(body, "close", None)
        if close is not None:
            close()
    if not isinstance(content, bytes):
        raise ValueError(f"S3 object body is not bytes: {key}")
    return pq.read_table(pa.BufferReader(content))


def _rows(
    table: pa.Table,
    *,
    table_name: str,
    columns: tuple[str, ...],
) -> list[dict[str, object]]:
    missing = set(columns) - set(table.column_names)
    if missing:
        raise ValueError(
            f"Silver table {table_name} is missing columns: "
            + ", ".join(sorted(missing))
        )
    return table.select(columns).to_pylist()


def _as_date(value: object, *, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise ValueError(f"Silver field {field} is not a date")


def _category_for_sealed_product(name: str) -> str | None:
    normalized_name = name.casefold()
    for category in _SEALED_CATEGORIES:
        if category.casefold() in normalized_name:
            return category
    return None


def _collection_series(name: str, abbreviation: str) -> str | None:
    collection_name = f"{abbreviation} {name}"
    if "scarlet" in collection_name.casefold() and "violet" in collection_name.casefold():
        return "Scarlet & Violet"
    if (
        "mega evolution" in collection_name.casefold()
        or re.search(r"\bME\d{2}\b", collection_name, flags=re.IGNORECASE)
    ):
        return "Mega Evolution"
    return None


def _latest_closing_quotes(
    rows: list[dict[str, object]],
) -> tuple[list[date], dict[date, dict[str, object]]]:
    latest_by_date: dict[date, dict[str, object]] = {}
    for row in rows:
        bulletin = row.get("boletim")
        if not isinstance(bulletin, str) or not bulletin.startswith("Fechamento"):
            continue
        quote_date = _as_date(row.get("data"), field="cambio_diario.data")
        timestamp = row.get("data_hora_cotacao")
        if not isinstance(timestamp, datetime):
            raise ValueError("Silver field cambio_diario.data_hora_cotacao is not a timestamp")
        if row.get("cotacao_venda") is None:
            raise ValueError("Silver closing PTAX has no cotacao_venda")

        current = latest_by_date.get(quote_date)
        if current is None or (
            timestamp,
            str(row.get("chave_raw", "")),
        ) > (
            current["data_hora_cotacao"],
            str(current.get("chave_raw", "")),
        ):
            latest_by_date[quote_date] = row
    dates = sorted(latest_by_date)
    return dates, latest_by_date


def _asof_quote(
    target_date: date,
    quote_dates: list[date],
    quotes_by_date: dict[date, dict[str, object]],
) -> dict[str, object] | None:
    index = bisect_right(quote_dates, target_date) - 1
    if index < 0:
        return None
    return quotes_by_date[quote_dates[index]]


def _asof_price_quotes(
    price_rows: list[dict[str, object]],
    quote_dates: list[date],
    quotes_by_date: dict[date, dict[str, object]],
) -> list[tuple[float | None, date | None]]:
    price_date_schema = pa.schema(
        [
            ("row_id", pa.int64()),
            ("data", pa.date32()),
        ]
    )
    quote_schema = pa.schema(
        [
            ("data", pa.date32()),
            ("cotacao_venda", pa.float64()),
        ]
    )
    price_dates = pa.Table.from_pylist(
        [
            {"row_id": row_id, "data": row["data"]}
            for row_id, row in enumerate(price_rows)
        ],
        schema=price_date_schema,
    )
    closing_quotes = pa.Table.from_pylist(
        [
            {
                "data": quote_date,
                "cotacao_venda": quotes_by_date[quote_date]["cotacao_venda"],
            }
            for quote_date in quote_dates
        ],
        schema=quote_schema,
    )

    connection = duckdb.connect(":memory:")
    try:
        connection.register("price_dates", price_dates)
        connection.register("closing_quotes", closing_quotes)
        joined_rows = connection.execute(
            """
            SELECT p.row_id, q.cotacao_venda, q.data AS data_ptax
            FROM price_dates AS p
            ASOF LEFT JOIN closing_quotes AS q
                ON p.data >= q.data
            ORDER BY p.row_id
            """
        ).fetchall()
    finally:
        connection.close()

    if len(joined_rows) != len(price_rows):
        raise RuntimeError("DuckDB ASOF JOIN changed the price row count")

    matched_quotes = []
    for row_id, applied_rate, quote_date in joined_rows:
        if row_id != len(matched_quotes):
            raise RuntimeError("DuckDB ASOF JOIN returned prices out of order")
        if applied_rate is not None and not isinstance(applied_rate, (int, float)):
            raise ValueError("DuckDB ASOF JOIN returned an invalid PTAX rate")
        if quote_date is not None and not isinstance(quote_date, date):
            raise ValueError("DuckDB ASOF JOIN returned an invalid PTAX date")
        matched_quotes.append(
            (
                float(applied_rate) if applied_rate is not None else None,
                quote_date,
            )
        )
    return matched_quotes


def _arrow_table(
    name: str,
    rows: list[dict[str, object]],
) -> pa.Table:
    return pa.Table.from_pylist(rows, schema=GOLD_TABLE_SCHEMAS[name])


def build_gold(
    s3_client: GoldS3Client,
    *,
    bucket: str,
) -> dict[str, pa.Table]:
    collection_rows = _rows(
        _read_parquet(s3_client, bucket=bucket, key=_SILVER_KEYS["colecao"]),
        table_name="colecao",
        columns=("group_id", "nome", "sigla", "data_lancamento", "responsavel"),
    )
    if len(collection_rows) != 1 or collection_rows[0]["group_id"] != GROUP_ID:
        raise ValueError("Silver collection must contain exactly group_id=24587")
    collection = collection_rows[0]
    dim_collection_rows = [
        {
            **collection,
            "data_lancamento": _as_date(
                collection["data_lancamento"],
                field="colecao.data_lancamento",
            ),
            "serie": _collection_series(
                str(collection["nome"]),
                str(collection["sigla"]),
            ),
        }
    ]

    product_rows = _rows(
        _read_parquet(s3_client, bucket=bucket, key=_SILVER_KEYS["produto"]),
        table_name="produto",
        columns=(
            "product_id",
            "group_id",
            "nome",
            "tipo_produto",
            "raridade",
            "numero",
            "image_url",
            "url",
        ),
    )
    products_by_id = {}
    dim_product_rows = []
    for product in product_rows:
        if product["group_id"] != GROUP_ID:
            continue
        product_id = product["product_id"]
        if product_id in products_by_id:
            raise ValueError(f"Duplicate silver product_id: {product_id}")
        products_by_id[product_id] = product
        dim_product_rows.append(
            {
                **product,
                "categoria_selado": (
                    _category_for_sealed_product(str(product["nome"]))
                    if product["tipo_produto"] == "selado"
                    else None
                ),
            }
        )
    dim_product_rows.sort(key=lambda product: product["product_id"])

    price_rows = []
    for key in _list_price_keys(s3_client, bucket=bucket):
        rows = _rows(
            _read_parquet(s3_client, bucket=bucket, key=key),
            table_name="preco_diario",
            columns=(
                "data",
                "product_id",
                "group_id",
                "acabamento",
                "market_price",
                "low_price",
                "mid_price",
                "high_price",
                "moeda",
                "chave_raw",
            ),
        )
        for row in rows:
            if row["group_id"] != GROUP_ID:
                continue
            if row["moeda"] != "USD":
                raise ValueError("Silver price rows must use USD")
            if row["product_id"] not in products_by_id:
                raise ValueError(
                    f"Silver price references unknown product_id: {row['product_id']}"
                )
            if not isinstance(row["acabamento"], str):
                raise ValueError("Silver price rows must have an acabamento")
            row["data"] = _as_date(row["data"], field="preco_diario.data")
            price_rows.append(row)
    price_rows.sort(
        key=lambda row: (
            row["data"],
            row["product_id"],
            row["acabamento"],
        )
    )
    price_grains = [
        (row["data"], row["group_id"], row["product_id"], row["acabamento"])
        for row in price_rows
    ]
    if len(price_grains) != len(set(price_grains)):
        raise ValueError("Silver price rows contain duplicate product/day/finish")

    exchange_rows = _rows(
        _read_parquet(
            s3_client,
            bucket=bucket,
            key=_SILVER_KEYS["cambio_diario"],
        ),
        table_name="cambio_diario",
        columns=(
            "data",
            "cotacao_compra",
            "cotacao_venda",
            "data_hora_cotacao",
            "boletim",
            "chave_raw",
        ),
    )
    quote_dates, quotes_by_date = _latest_closing_quotes(exchange_rows)

    cdi_rows = _rows(
        _read_parquet(s3_client, bucket=bucket, key=_SILVER_KEYS["cdi_diario"]),
        table_name="cdi_diario",
        columns=("data", "taxa_dia", "chave_raw"),
    )
    cdi_by_date = {}
    for row in cdi_rows:
        cdi_date = _as_date(row["data"], field="cdi_diario.data")
        current = cdi_by_date.get(cdi_date)
        if current is None or str(row["chave_raw"]) > str(current["chave_raw"]):
            cdi_by_date[cdi_date] = row

    source_dates = [row["data"] for row in price_rows]
    source_dates.extend(quote_dates)
    source_dates.extend(cdi_by_date)
    calendar_dates = []
    if source_dates:
        current_date = min(source_dates)
        last_date = max(source_dates)
        while current_date <= last_date:
            calendar_dates.append(current_date)
            current_date += timedelta(days=1)

    fact_exchange_rows = []
    for calendar_date in calendar_dates:
        quote = _asof_quote(calendar_date, quote_dates, quotes_by_date)
        cdi = cdi_by_date.get(calendar_date)
        fact_exchange_rows.append(
            {
                "data": calendar_date,
                "cotacao_compra": quote["cotacao_compra"] if quote else None,
                "cotacao_venda": quote["cotacao_venda"] if quote else None,
                "data_ptax": quote["data"] if quote else None,
                "data_hora_cotacao": (
                    quote["data_hora_cotacao"] if quote else None
                ),
                "taxa_cdi": cdi["taxa_dia"] if cdi else 0.0,
                "chave_ptax_raw": quote["chave_raw"] if quote else None,
                "chave_cdi_raw": cdi["chave_raw"] if cdi else None,
            }
        )

    fact_price_rows = []
    price_quotes = _asof_price_quotes(
        price_rows,
        quote_dates,
        quotes_by_date,
    )
    for row, (applied_rate, applied_quote_date) in zip(
        price_rows,
        price_quotes,
        strict=True,
    ):
        market_price = row["market_price"]
        fact_price_rows.append(
            {
                "data": row["data"],
                "product_id": row["product_id"],
                "group_id": row["group_id"],
                "acabamento": row["acabamento"],
                "market_price_usd": market_price,
                "low_price_usd": row["low_price"],
                "mid_price_usd": row["mid_price"],
                "high_price_usd": row["high_price"],
                "market_price_brl": (
                    market_price * applied_rate
                    if market_price is not None and applied_rate is not None
                    else None
                ),
                "cotacao_aplicada": applied_rate,
                "data_ptax": applied_quote_date,
                "chave_raw": row["chave_raw"],
            }
        )

    dimension_dates = [
        {
            "data": calendar_date,
            "dia_semana": calendar_date.isoweekday(),
            "semana": calendar_date.isocalendar().week,
            "mes": calendar_date.month,
        }
        for calendar_date in calendar_dates
    ]
    finish_rows = [
        {"acabamento": acabamento}
        for acabamento in sorted({row["acabamento"] for row in price_rows})
    ]

    return {
        "fato_preco_diario": _arrow_table(
            "fato_preco_diario",
            fact_price_rows,
        ),
        "fato_cambio_diario": _arrow_table(
            "fato_cambio_diario",
            fact_exchange_rows,
        ),
        "dim_produto": _arrow_table("dim_produto", dim_product_rows),
        "dim_colecao": _arrow_table("dim_colecao", dim_collection_rows),
        "dim_data": _arrow_table("dim_data", dimension_dates),
        "dim_acabamento": _arrow_table("dim_acabamento", finish_rows),
    }


def persist_gold(
    s3_client: GoldS3Client,
    tables: Mapping[str, pa.Table],
    *,
    bucket: str,
    duckdb_path: str | Path = "gold.duckdb",
) -> list[str]:
    expected_tables = set(GOLD_TABLE_SCHEMAS)
    if set(tables) != expected_tables:
        raise ValueError("Gold persistence requires exactly the six gold tables")
    for table_name, schema in GOLD_TABLE_SCHEMAS.items():
        if tables[table_name].schema != schema:
            raise ValueError(f"Gold table {table_name} has an invalid schema")

    temporary_paths = []
    output_keys = []
    try:
        parquet_paths = {}
        for table_name in GOLD_TABLE_SCHEMAS:
            key = f"gold/group_id={GROUP_ID}/{table_name}.parquet"
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix="tcg-gold-",
                suffix=".parquet",
                delete=False,
            ) as parquet_file:
                parquet_path = Path(parquet_file.name)
                temporary_paths.append(parquet_path)
                pq.write_table(tables[table_name], parquet_file)
            parquet_paths[table_name] = parquet_path
            s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=parquet_path.read_bytes(),
            )
            output_keys.append(key)

        connection = duckdb.connect(str(duckdb_path))
        try:
            for table_name, parquet_path in parquet_paths.items():
                connection.execute(
                    f'CREATE OR REPLACE TABLE "{table_name}" '
                    "AS SELECT * FROM read_parquet(?)",
                    [str(parquet_path)],
                )
        finally:
            connection.close()
    finally:
        cleanup_errors = []
        for parquet_path in temporary_paths:
            try:
                parquet_path.unlink(missing_ok=True)
            except OSError as error:
                cleanup_errors.append(error)
        if cleanup_errors:
            raise cleanup_errors[0]

    return output_keys
