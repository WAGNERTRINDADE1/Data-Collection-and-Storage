from datetime import date

import duckdb
import pytest

from src.tcg_pipeline.queries import query_pergunta_1


def _price_row(product_id, price_date, price_usd, quote):
    return (
        price_date,
        product_id,
        24587,
        "Normal",
        price_usd,
        price_usd * quote if price_usd is not None else None,
        quote,
        price_date,
    )


def _database():
    connection = duckdb.connect(":memory:")
    connection.execute(
        """
        CREATE TABLE dim_produto (
            group_id BIGINT,
            product_id BIGINT,
            nome VARCHAR,
            tipo_produto VARCHAR,
            raridade VARCHAR,
            image_url VARCHAR,
            url VARCHAR
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE fato_preco_diario (
            data DATE,
            product_id BIGINT,
            group_id BIGINT,
            acabamento VARCHAR,
            market_price_usd DOUBLE,
            market_price_brl DOUBLE,
            cotacao_aplicada DOUBLE,
            data_ptax DATE
        )
        """
    )

    products = [
        (24587, 1, "Known card", "carta", "Double Rare", "image-1", "url-1")
    ]
    prices = [
        _price_row(1, date(2026, 12, 1), 100.0, 5.0),
        _price_row(1, date(2026, 12, 2), 110.0, 5.25),
    ]

    for product_id, change_percent in enumerate(
        (2, 3, 4, 5, 6, 7, 8, 9, 10, 11), start=101
    ):
        products.append(
            (
                24587,
                product_id,
                f"Gainer {product_id}",
                "carta",
                "Rare",
                f"image-{product_id}",
                f"url-{product_id}",
            )
        )
        initial = 10.0
        prices.extend(
            (
                _price_row(product_id, date(2026, 12, 1), initial, 5.0),
                _price_row(
                    product_id,
                    date(2026, 12, 2),
                    initial * (1 + change_percent / 100),
                    5.25,
                ),
            )
        )

    for product_id, decrease_percent in enumerate(range(6, 17), start=201):
        products.append(
            (
                24587,
                product_id,
                f"Loser {product_id}",
                "carta",
                "Rare",
                f"image-{product_id}",
                f"url-{product_id}",
            )
        )
        initial = 10.0
        prices.extend(
            (
                _price_row(product_id, date(2026, 12, 1), initial, 5.0),
                _price_row(
                    product_id,
                    date(2026, 12, 2),
                    initial * (1 - decrease_percent / 100),
                    5.25,
                ),
            )
        )

    products.extend(
        (
            (24587, 301, "Code", "carta", "Code Card", "image-301", "url-301"),
            (24587, 302, "Cheap", "carta", "Common", "image-302", "url-302"),
            (24587, 303, "Sealed box", "selado", None, "image-303", "url-303"),
        )
    )
    for product_id, initial, final in (
        (301, 100.0, 1.0),
        (302, 0.99, 2.0),
        (303, 100.0, 1.0),
    ):
        prices.extend(
            (
                _price_row(product_id, date(2026, 12, 1), initial, 5.0),
                _price_row(product_id, date(2026, 12, 2), final, 5.25),
            )
        )

    connection.executemany(
        "INSERT INTO dim_produto VALUES (?, ?, ?, ?, ?, ?, ?)", products
    )
    connection.executemany(
        "INSERT INTO fato_preco_diario VALUES (?, ?, ?, ?, ?, ?, ?, ?)", prices
    )
    return connection


def test_pergunta_1_rankings_decomposition_and_filters(monkeypatch, tmp_path):
    connection = _database()
    monkeypatch.chdir(tmp_path)

    result = query_pergunta_1(connection)
    columns = [description[0] for description in result.description]
    rows = [dict(zip(columns, row)) for row in result.fetchall()]

    highs = [row for row in rows if row["ranking"] == "alta"]
    lows = [row for row in rows if row["ranking"] == "baixa"]
    assert len(highs) == 10
    assert len(lows) == 10
    assert [row["posicao"] for row in highs] == list(range(1, 11))
    assert [row["posicao"] for row in lows] == list(range(1, 11))
    assert all(row["product_id"] not in {301, 302, 303} for row in rows)
    assert 101 not in {row["product_id"] for row in highs}
    assert 201 not in {row["product_id"] for row in lows}

    known_card = next(row for row in highs if row["product_id"] == 1)
    assert known_card["nome"] == "Known card"
    assert known_card["raridade"] == "Double Rare"
    assert known_card["acabamento"] == "Normal"
    assert known_card["image_url"] == "image-1"
    assert known_card["url"] == "url-1"
    assert known_card["preco_inicial_usd"] == 100.0
    assert known_card["preco_final_usd"] == 110.0
    assert known_card["preco_inicial_brl"] == 500.0
    assert known_card["preco_final_brl"] == 577.5
    assert known_card["variacao_carta_brl"] == 50.0
    assert known_card["variacao_cambio_brl"] == 25.0
    assert known_card["variacao_cruzado_brl"] == 2.5
    assert known_card["variacao_carta_percentual"] == pytest.approx(10.0)
    assert known_card["variacao_cambio_percentual"] == pytest.approx(5.0)
    assert known_card["variacao_cruzado_percentual"] == pytest.approx(0.5)
    assert known_card["variacao_total_percentual"] == pytest.approx(15.5)

    connection.close()
