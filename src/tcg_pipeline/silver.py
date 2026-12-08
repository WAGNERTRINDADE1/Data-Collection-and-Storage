import io
import json
import re
from collections.abc import Mapping
from datetime import date, datetime
from typing import Protocol

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel

from .models import (
    CambioDiario,
    CdiDiario,
    Colecao,
    PrecoDiario,
    Produto,
)
from .quarantine import log_rejection_counts, validate_or_quarantine


GROUP_ID = 24587
_RAW_PREFIXES = {
    "tcgplayer": f"raw/tcgplayer/group_id={GROUP_ID}/",
    "bcb_ptax": f"raw/bcb_ptax/group_id={GROUP_ID}/",
    "bcb_cdi": f"raw/bcb_cdi/group_id={GROUP_ID}/",
}
_RAW_KEY_PATTERN = re.compile(
    r"raw/(?:tcgplayer|bcb_ptax|bcb_cdi)/"
    r"group_id=24587/data=(?P<date>\d{4}-\d{2}-\d{2})/"
    r"[a-z_]+\.json"
)

_COLECAO_SCHEMA = pa.schema(
    [
        ("group_id", pa.int64()),
        ("nome", pa.string()),
        ("sigla", pa.string()),
        ("data_lancamento", pa.date32()),
        ("responsavel", pa.string()),
    ]
)
_PRODUTO_SCHEMA = pa.schema(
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
_PRECO_DIARIO_SCHEMA = pa.schema(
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
_CAMBIO_DIARIO_SCHEMA = pa.schema(
    [
        ("data", pa.date32()),
        ("cotacao_compra", pa.float64()),
        ("cotacao_venda", pa.float64()),
        ("data_hora_cotacao", pa.timestamp("us")),
        ("boletim", pa.string()),
        ("chave_raw", pa.string()),
    ]
)
_CDI_DIARIO_SCHEMA = pa.schema(
    [
        ("data", pa.date32()),
        ("taxa_dia", pa.float64()),
        ("chave_raw", pa.string()),
    ]
)


class SilverS3Client(Protocol):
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


def _list_keys(
    s3_client: SilverS3Client,
    *,
    bucket: str,
    prefix: str,
) -> list[str]:
    keys = []
    continuation_token = None
    seen_tokens = set()

    while True:
        arguments = {"Bucket": bucket, "Prefix": prefix}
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
            keys.append(key)

        if not response.get("IsTruncated", False):
            break
        next_token = response.get("NextContinuationToken")
        if not isinstance(next_token, str) or next_token in seen_tokens:
            raise RuntimeError("S3 list response has an invalid continuation token")
        seen_tokens.add(next_token)
        continuation_token = next_token

    return sorted(set(keys))


def _partition_date(key: str) -> date:
    match = _RAW_KEY_PATTERN.fullmatch(key)
    if match is None:
        raise ValueError(f"Unsupported raw object key: {key}")
    try:
        return date.fromisoformat(match.group("date"))
    except ValueError as error:
        raise ValueError(f"Raw object key has an invalid date: {key}") from error


def _partitioned_files(
    s3_client: SilverS3Client,
    *,
    bucket: str,
    prefix: str,
    filename: str,
) -> list[tuple[date, str]]:
    files = []
    for key in _list_keys(s3_client, bucket=bucket, prefix=prefix):
        if key.endswith(f"/{filename}"):
            files.append((_partition_date(key), key))
    return sorted(files)


def _read_json(
    s3_client: SilverS3Client,
    *,
    bucket: str,
    key: str,
) -> object:
    response = s3_client.get_object(Bucket=bucket, Key=key)
    body = response["Body"]
    try:
        content = body.read()
    finally:
        close = getattr(body, "close", None)
        if close is not None:
            close()
    try:
        return json.loads(content)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"Raw object is not valid JSON: {key}") from error


def _array_field(payload: object, field: str, *, key: str) -> list[object]:
    if not isinstance(payload, Mapping):
        raise ValueError(f"Raw object has no {field} array: {key}")
    values = payload.get(field)
    if not isinstance(values, list):
        raise ValueError(f"Raw object has no {field} array: {key}")
    return values


def _raw_array(payload: object, *, key: str) -> list[object]:
    if not isinstance(payload, list):
        raise ValueError(f"Raw object is not a JSON array: {key}")
    return payload


def _group_validation_data(
    group: Mapping[str, object],
    *,
    responsavel: str,
) -> dict[str, object]:
    published_on = group.get("publishedOn")
    release_date = None
    if isinstance(published_on, str):
        try:
            release_date = datetime.fromisoformat(published_on).date()
        except ValueError:
            pass

    return {
        "group_id": group.get("groupId"),
        "nome": group.get("name"),
        "sigla": group.get("abbreviation"),
        "data_lancamento": release_date,
        "responsavel": responsavel,
    }


def _product_validation_data(product: Mapping[str, object]) -> dict[str, object]:
    extended_data = product.get("extendedData", [])
    entries = extended_data if isinstance(extended_data, list) else []
    rarity_entry = next(
        (
            entry
            for entry in entries
            if isinstance(entry, Mapping) and entry.get("name") == "Rarity"
        ),
        None,
    )
    number_entry = next(
        (
            entry
            for entry in entries
            if isinstance(entry, Mapping) and entry.get("name") == "Number"
        ),
        None,
    )
    return {
        "product_id": product.get("productId"),
        "group_id": GROUP_ID,
        "nome": product.get("name"),
        "tipo_produto": (
            "selado"
            if rarity_entry is None and number_entry is None
            else "carta"
        ),
        "raridade": rarity_entry.get("value") if rarity_entry else None,
        "numero": number_entry.get("value") if number_entry else None,
        "image_url": product.get("imageUrl"),
        "url": product.get("url"),
    }


def _cdi_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        return None


def _cdi_rate(value: object) -> object:
    if not isinstance(value, str):
        return value
    try:
        return float(value)
    except ValueError:
        return None


def _validate_record(
    source_record: object,
    validation_data: object,
    model: type[BaseModel],
    *,
    table: str,
    raw_key: str,
    s3_client: SilverS3Client,
    bucket: str,
    rejection_counts: dict[str, int],
) -> BaseModel | None:
    return validate_or_quarantine(
        source_record,
        model,
        validation_data=validation_data,
        table=table,
        raw_key=raw_key,
        s3_client=s3_client,
        bucket=bucket,
        rejection_counts=rejection_counts,
    )


def _parquet_bytes(records: list[dict[str, object]], schema: pa.Schema) -> bytes:
    table = pa.Table.from_pylist(records, schema=schema)
    output = io.BytesIO()
    pq.write_table(table, output)
    return output.getvalue()


def _write_parquet(
    s3_client: SilverS3Client,
    *,
    bucket: str,
    key: str,
    records: list[dict[str, object]],
    schema: pa.Schema,
) -> None:
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=_parquet_bytes(records, schema),
    )


def build_silver(
    s3_client: SilverS3Client,
    *,
    bucket: str,
    responsavel: str,
) -> list[str]:
    rejection_counts: dict[str, int] = {}
    groups_files = _partitioned_files(
        s3_client,
        bucket=bucket,
        prefix=_RAW_PREFIXES["tcgplayer"],
        filename="groups.json",
    )
    products_files = _partitioned_files(
        s3_client,
        bucket=bucket,
        prefix=_RAW_PREFIXES["tcgplayer"],
        filename="products.json",
    )
    prices_files = _partitioned_files(
        s3_client,
        bucket=bucket,
        prefix=_RAW_PREFIXES["tcgplayer"],
        filename="prices.json",
    )
    ptax_files = _partitioned_files(
        s3_client,
        bucket=bucket,
        prefix=_RAW_PREFIXES["bcb_ptax"],
        filename="cotacao.json",
    )
    cdi_files = _partitioned_files(
        s3_client,
        bucket=bucket,
        prefix=_RAW_PREFIXES["bcb_cdi"],
        filename="cdi.json",
    )
    if not groups_files or not products_files:
        raise ValueError("Raw groups.json and products.json are required")

    latest_groups_key = groups_files[-1][1]
    groups = _array_field(
        _read_json(s3_client, bucket=bucket, key=latest_groups_key),
        "results",
        key=latest_groups_key,
    )
    matching_groups = [
        group
        for group in groups
        if isinstance(group, Mapping) and group.get("groupId") == GROUP_ID
    ]
    if not matching_groups:
        raise ValueError(f"group_id={GROUP_ID} is absent from {latest_groups_key}")

    collection_source = matching_groups[-1]
    collection_model = _validate_record(
        collection_source,
        _group_validation_data(collection_source, responsavel=responsavel),
        Colecao,
        table="colecao",
        raw_key=latest_groups_key,
        s3_client=s3_client,
        bucket=bucket,
        rejection_counts=rejection_counts,
    )
    collection_rows = (
        [collection_model.model_dump()] if collection_model is not None else []
    )

    latest_products_key = products_files[-1][1]
    products = _array_field(
        _read_json(s3_client, bucket=bucket, key=latest_products_key),
        "results",
        key=latest_products_key,
    )
    product_rows = []
    for product_source in products:
        if (
            isinstance(product_source, Mapping)
            and product_source.get("groupId", GROUP_ID) != GROUP_ID
        ):
            continue
        validation_data = (
            _product_validation_data(product_source)
            if isinstance(product_source, Mapping)
            else product_source
        )
        product_model = _validate_record(
            product_source,
            validation_data,
            Produto,
            table="produto",
            raw_key=latest_products_key,
            s3_client=s3_client,
            bucket=bucket,
            rejection_counts=rejection_counts,
        )
        if product_model is not None:
            product_rows.append(product_model.model_dump())
    product_rows.sort(key=lambda product: product["product_id"])

    price_rows_by_date = {}
    for price_date, prices_key in prices_files:
        source_prices = _array_field(
            _read_json(s3_client, bucket=bucket, key=prices_key),
            "results",
            key=prices_key,
        )
        price_rows = {}
        for price_source in source_prices:
            if isinstance(price_source, Mapping):
                validation_data = {
                    "data": price_date,
                    "product_id": price_source.get("productId"),
                    "group_id": GROUP_ID,
                    "acabamento": price_source.get("subTypeName"),
                    "market_price": price_source.get("marketPrice"),
                    "low_price": price_source.get("lowPrice"),
                    "mid_price": price_source.get("midPrice"),
                    "high_price": price_source.get("highPrice"),
                    "moeda": "USD",
                    "fonte": "tcgcsv",
                    "chave_raw": prices_key,
                }
            else:
                validation_data = price_source
            price_model = _validate_record(
                price_source,
                validation_data,
                PrecoDiario,
                table="preco_diario",
                raw_key=prices_key,
                s3_client=s3_client,
                bucket=bucket,
                rejection_counts=rejection_counts,
            )
            if price_model is not None:
                price = price_model.model_dump()
                price_rows[(price["product_id"], price["acabamento"])] = price
        price_rows_by_date[price_date] = sorted(
            price_rows.values(),
            key=lambda price: (price["product_id"], price["acabamento"]),
        )

    exchange_rows = []
    for _, ptax_key in ptax_files:
        bulletins = _array_field(
            _read_json(s3_client, bucket=bucket, key=ptax_key),
            "value",
            key=ptax_key,
        )
        ptax_date = _partition_date(ptax_key)
        for bulletin in bulletins:
            if (
                not isinstance(bulletin, Mapping)
                or not isinstance(bulletin.get("tipoBoletim"), str)
                or not bulletin["tipoBoletim"].startswith("Fechamento")
            ):
                continue
            validation_data = {
                "data": ptax_date,
                "cotacao_compra": bulletin.get("cotacaoCompra"),
                "cotacao_venda": bulletin.get("cotacaoVenda"),
                "data_hora_cotacao": bulletin.get("dataHoraCotacao"),
                "boletim": "Fechamento",
                "chave_raw": ptax_key,
            }
            exchange_model = _validate_record(
                bulletin,
                validation_data,
                CambioDiario,
                table="cambio_diario",
                raw_key=ptax_key,
                s3_client=s3_client,
                bucket=bucket,
                rejection_counts=rejection_counts,
            )
            if exchange_model is not None:
                exchange_rows.append(exchange_model.model_dump())
    exchange_rows.sort(key=lambda row: row["data"])

    latest_cdi_snapshot_by_date = {}
    cdi_rows_by_date = {}
    for snapshot_date, cdi_key in cdi_files:
        source_rows = _raw_array(
            _read_json(s3_client, bucket=bucket, key=cdi_key),
            key=cdi_key,
        )
        for source_record in source_rows:
            if isinstance(source_record, Mapping):
                record_date = _cdi_date(source_record.get("data"))
                validation_data = {
                    "data": record_date,
                    "taxa_dia": _cdi_rate(source_record.get("valor")),
                    "chave_raw": cdi_key,
                }
            else:
                record_date = None
                validation_data = source_record
            cdi_model = _validate_record(
                source_record,
                validation_data,
                CdiDiario,
                table="cdi_diario",
                raw_key=cdi_key,
                s3_client=s3_client,
                bucket=bucket,
                rejection_counts=rejection_counts,
            )
            if record_date is not None and (
                record_date not in latest_cdi_snapshot_by_date
                or snapshot_date >= latest_cdi_snapshot_by_date[record_date]
            ):
                latest_cdi_snapshot_by_date[record_date] = snapshot_date
                if cdi_model is None:
                    cdi_rows_by_date.pop(record_date, None)
                else:
                    cdi_rows_by_date[record_date] = cdi_model.model_dump()
    cdi_rows = [
        cdi_rows_by_date[key] for key in sorted(cdi_rows_by_date)
    ]

    output_keys = []
    output_definitions = (
        (
            f"silver/colecao/group_id={GROUP_ID}/colecao.parquet",
            collection_rows,
            _COLECAO_SCHEMA,
        ),
        (
            f"silver/produto/group_id={GROUP_ID}/produto.parquet",
            product_rows,
            _PRODUTO_SCHEMA,
        ),
    )
    for key, records, schema in output_definitions:
        _write_parquet(
            s3_client,
            bucket=bucket,
            key=key,
            records=records,
            schema=schema,
        )
        output_keys.append(key)

    for price_date, records in sorted(price_rows_by_date.items()):
        key = (
            f"silver/preco_diario/group_id={GROUP_ID}/"
            f"data={price_date.isoformat()}/preco.parquet"
        )
        _write_parquet(
            s3_client,
            bucket=bucket,
            key=key,
            records=records,
            schema=_PRECO_DIARIO_SCHEMA,
        )
        output_keys.append(key)

    for key, records, schema in (
        (
            f"silver/cambio_diario/group_id={GROUP_ID}/cambio.parquet",
            exchange_rows,
            _CAMBIO_DIARIO_SCHEMA,
        ),
        (
            f"silver/cdi_diario/group_id={GROUP_ID}/cdi.parquet",
            cdi_rows,
            _CDI_DIARIO_SCHEMA,
        ),
    ):
        _write_parquet(
            s3_client,
            bucket=bucket,
            key=key,
            records=records,
            schema=schema,
        )
        output_keys.append(key)

    log_rejection_counts(rejection_counts)
    return output_keys
