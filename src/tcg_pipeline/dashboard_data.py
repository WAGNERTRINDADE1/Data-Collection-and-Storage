import os
from pathlib import Path
from typing import Any

import duckdb

from tcg_pipeline.queries import (
    query_pergunta_1,
    query_pergunta_2,
    query_pergunta_4,
)


Currency = str
DashboardRow = dict[str, Any]


def get_gold_database_path() -> Path:
    configured_path = os.getenv("GOLD_DB_PATH")
    if configured_path:
        return Path(configured_path).expanduser().resolve()
    return Path(__file__).resolve().parents[2] / "gold.duckdb"


def missing_database_message(database_path: Path) -> str:
    return (
        f"Não encontrei o banco Gold em {database_path}. Rode "
        "`python -m tcg_pipeline.cli rebuild --responsavel ...` e tente novamente."
    )


def open_gold_database(
    database_path: Path | None = None,
) -> duckdb.DuckDBPyConnection:
    resolved_path = (
        Path(database_path).expanduser().resolve()
        if database_path is not None
        else get_gold_database_path()
    )
    if not resolved_path.is_file():
        raise FileNotFoundError(missing_database_message(resolved_path))
    return duckdb.connect(str(resolved_path), read_only=True)


def _records(connection: duckdb.DuckDBPyConnection) -> list[DashboardRow]:
    columns = [column[0] for column in connection.description or ()]
    return [dict(zip(columns, row)) for row in connection.fetchall()]


def _normalize_currency(currency: Currency) -> Currency:
    normalized = currency.upper()
    if normalized not in {"BRL", "USD"}:
        raise ValueError("currency must be 'BRL' or 'USD'")
    return normalized


def _raw_price_key(
    connection: duckdb.DuckDBPyConnection,
    *,
    group_id: int,
    product_id: int,
    acabamento: str,
    price_date: Any,
) -> str | None:
    row = connection.execute(
        """
        SELECT chave_raw
        FROM fato_preco_diario
        WHERE group_id = ?
            AND product_id = ?
            AND acabamento = ?
            AND data = ?
        """,
        [group_id, product_id, acabamento, price_date],
    ).fetchone()
    return row[0] if row is not None else None


def get_pergunta_1_data(
    connection: duckdb.DuckDBPyConnection,
    *,
    currency: Currency = "BRL",
) -> dict[str, list[DashboardRow]]:
    currency = _normalize_currency(currency)
    records = _records(query_pergunta_1(connection))
    rankings: dict[str, list[DashboardRow]] = {"altas": [], "baixas": []}
    price_suffix = "brl" if currency == "BRL" else "usd"

    for record in records:
        initial_price = record[f"preco_inicial_{price_suffix}"]
        final_price = record[f"preco_final_{price_suffix}"]
        initial_raw_key = _raw_price_key(
            connection,
            group_id=record["group_id"],
            product_id=record["product_id"],
            acabamento=record["acabamento"],
            price_date=record["data_inicial"],
        )
        final_raw_key = _raw_price_key(
            connection,
            group_id=record["group_id"],
            product_id=record["product_id"],
            acabamento=record["acabamento"],
            price_date=record["data_final"],
        )
        rankings["altas" if record["ranking"] == "alta" else "baixas"].append(
            {
                "product_id": record["product_id"],
                "nome": record["nome"],
                "raridade": record["raridade"],
                "acabamento": record["acabamento"],
                "image_url": record["image_url"],
                "url": record["url"],
                "data_inicial": record["data_inicial"],
                "data_final": record["data_final"],
                "chave_raw_inicial": initial_raw_key,
                "chave_raw_final": final_raw_key,
                "moeda": currency,
                "preco_inicial": initial_price,
                "preco_final": final_price,
                "variacao_total": final_price - initial_price,
                "variacao_percentual_brl": record[
                    "variacao_total_percentual"
                ],
                "decomposicao_brl": [
                    {
                        "componente": "carta",
                        "valor_brl": record["variacao_carta_brl"],
                        "percentual": record["variacao_carta_percentual"],
                    },
                    {
                        "componente": "câmbio",
                        "valor_brl": record["variacao_cambio_brl"],
                        "percentual": record["variacao_cambio_percentual"],
                    },
                    {
                        "componente": "cruzado",
                        "valor_brl": record["variacao_cruzado_brl"],
                        "percentual": record["variacao_cruzado_percentual"],
                    },
                ],
            }
        )
    return rankings


def get_pergunta_2_data(
    connection: duckdb.DuckDBPyConnection,
) -> list[DashboardRow]:
    records = _records(query_pergunta_2(connection))
    return [
        {
            "serie": record["serie"],
            "data": record["data"],
            "indice_base_100": record["indice_base_100"],
            "quantidade_coorte": record["quantidade_coorte"],
        }
        for record in records
    ]


def get_pergunta_4_data(
    connection: duckdb.DuckDBPyConnection,
) -> dict[str, Any]:
    records = _records(query_pergunta_4(connection))
    rarity_rows = [
        {
            "raridade": record["raridade"],
            "participacao_percentual": record["participacao_percentual"],
        }
        for record in records
        if record["resultado"] == "participacao_raridade"
    ]
    cards_for_80 = [
        {
            "product_id": record["product_id"],
            "raridade": record["raridade"],
            "posicao_valor": record["posicao_valor"],
            "percentual_acumulado": record["percentual_acumulado"],
        }
        for record in records
        if record["resultado"] == "carta_80"
    ]
    summary = next(
        (record for record in records if record["resultado"] == "resumo_80"),
        {},
    )
    cohort_d0 = connection.execute(
        """
        WITH d0 AS (
            SELECT MIN(data) AS data
            FROM fato_preco_diario
            WHERE market_price_usd IS NOT NULL
        ),
        ranked_d0_finishes AS (
            SELECT
                price.group_id,
                price.product_id,
                price.acabamento,
                ROW_NUMBER() OVER (
                    PARTITION BY price.group_id, price.product_id
                    ORDER BY price.market_price_usd DESC, price.acabamento ASC
                ) AS finish_rank
            FROM fato_preco_diario AS price
            CROSS JOIN d0
            WHERE price.data = d0.data
                AND price.market_price_usd IS NOT NULL
        )
        SELECT COUNT(*)
        FROM ranked_d0_finishes AS selected
        JOIN dim_produto AS product
            ON product.group_id = selected.group_id
            AND product.product_id = selected.product_id
        WHERE selected.finish_rank = 1
            AND product.tipo_produto = 'carta'
            AND product.raridade IS NOT NULL
            AND product.raridade <> 'Code Card'
        """
    ).fetchone()[0]
    return {
        "participacao_por_raridade": rarity_rows,
        "cartas_80": cards_for_80,
        "cartas_necessarias_80": summary.get("cartas_necessarias_80"),
        "total_cartas_consideradas": summary.get("total_cartas_consideradas", 0),
        "coorte_d0": cohort_d0,
    }


def get_limites_data(connection: duckdb.DuckDBPyConnection) -> DashboardRow:
    row = connection.execute(
        """
        SELECT COUNT(DISTINCT data), MIN(data), MAX(data)
        FROM fato_preco_diario
        """
    ).fetchone()
    return {
        "dias_serie": row[0],
        "data_inicial": row[1],
        "data_final": row[2],
    }