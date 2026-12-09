from datetime import date

import duckdb
import pytest

from src.tcg_pipeline.queries import (
    query_pergunta_1,
    query_pergunta_2,
    query_pergunta_4,
)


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


def _pergunta_2_database():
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
    connection.execute("CREATE TABLE dim_data (data DATE)")

    products = [
        (24587, 1, "Sealed Alpha", "selado", None, None, None),
        (24587, 2, "Sealed Beta", "selado", None, None, None),
        (24587, 3, "Double Rare", "carta", "Double Rare", None, None),
        (24587, 4, "Ultra Rare", "carta", "Ultra Rare", None, None),
        (24587, 5, "Starts Later", "carta", "Ultra Rare", None, None),
        (24587, 6, "Code Card", "carta", "Code Card", None, None),
    ]
    dates = [date(2026, 12, day) for day in (1, 2, 3)]
    prices = []

    def add_price(product_id, price_date, finish, price_usd):
        quote = 5.0
        prices.append(
            (
                price_date,
                product_id,
                24587,
                finish,
                price_usd,
                price_usd * quote if price_usd is not None else None,
                quote,
                price_date,
            )
        )

    price_rows = {
        1: {
            1: {"Normal": 20.0, "Foil": 30.0},
            2: {"Foil": None, "Normal": 100.0},
            3: {"Foil": 45.0, "Normal": 100.0},
        },
        2: {
            1: {"Alpha": 10.0, "Beta": 10.0},
            2: {"Alpha": 20.0, "Beta": 200.0},
            3: {"Alpha": 15.0, "Beta": 200.0},
        },
        3: {
            1: {"Foil": 10.0, "Normal": 8.0},
            2: {"Foil": 12.0, "Normal": 100.0},
            3: {"Foil": 14.0, "Normal": 100.0},
        },
        4: {
            1: {"A-etched": 2.0, "Normal": 2.0},
            2: {"A-etched": None, "Normal": 100.0},
            3: {"A-etched": 3.0, "Normal": 100.0},
        },
        5: {
            1: {"Normal": None},
            2: {"Normal": 100.0},
            3: {"Normal": 100.0},
        },
        6: {
            1: {"Normal": 100.0},
            2: {"Normal": 200.0},
            3: {"Normal": 300.0},
        },
    }
    for product_id, rows_by_day in price_rows.items():
        for day, finishes in rows_by_day.items():
            for finish, price_usd in finishes.items():
                add_price(product_id, dates[day - 1], finish, price_usd)

    connection.executemany(
        "INSERT INTO dim_produto VALUES (?, ?, ?, ?, ?, ?, ?)", products
    )
    connection.executemany(
        "INSERT INTO fato_preco_diario VALUES (?, ?, ?, ?, ?, ?, ?, ?)", prices
    )
    connection.executemany("INSERT INTO dim_data VALUES (?)", [(day,) for day in dates])
    return connection


def test_pergunta_2_fixed_finish_cohort_nulls_and_base_100(monkeypatch, tmp_path):
    connection = _pergunta_2_database()
    monkeypatch.chdir(tmp_path)

    result = query_pergunta_2(connection)
    columns = [description[0] for description in result.description]
    rows = [dict(zip(columns, row)) for row in result.fetchall()]
    values = {(row["serie"], row["data"]): row for row in rows}
    sealed = "selados"
    cards = "cartas_double_rare_ou_superior"
    day_0, day_1, day_2 = [date(2026, 12, day) for day in (1, 2, 3)]

    assert len(rows) == 6
    assert values[(sealed, day_0)]["quantidade_coorte"] == 2
    assert values[(sealed, day_0)]["valor_brl"] == pytest.approx(100.0)
    assert values[(sealed, day_0)]["indice_base_100"] == pytest.approx(100.0)
    assert values[(sealed, day_1)]["valor_brl"] is None
    assert values[(sealed, day_1)]["indice_base_100"] is None
    assert values[(sealed, day_2)]["valor_brl"] == pytest.approx(150.0)
    assert values[(sealed, day_2)]["indice_base_100"] == pytest.approx(150.0)

    assert values[(cards, day_0)]["quantidade_coorte"] == 2
    assert values[(cards, day_0)]["valor_brl"] == pytest.approx(60.0)
    assert values[(cards, day_0)]["indice_base_100"] == pytest.approx(100.0)
    assert values[(cards, day_1)]["valor_brl"] is None
    assert values[(cards, day_1)]["indice_base_100"] is None
    assert values[(cards, day_2)]["valor_brl"] == pytest.approx(85.0)
    assert values[(cards, day_2)]["indice_base_100"] == pytest.approx(85 / 60 * 100)

    connection.close()


def _pergunta_4_database():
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
        (24587, 1, "Common card", "carta", "Common", None, None),
        (24587, 2, "Rare card 2", "carta", "Rare", None, None),
        (24587, 3, "Rare card 3", "carta", "Rare", None, None),
        (24587, 4, "Rare card 4", "carta", "Rare", None, None),
        (24587, 5, "Null price card", "carta", "Double Rare", None, None),
        (24587, 6, "Code card", "carta", "Code Card", None, None),
        (24587, 7, "Sealed box", "selado", None, None, None),
        (24587, 8, "Missing rarity", "carta", None, None, None),
        (24587, 9, "Starts after D0", "carta", "Ultra Rare", None, None),
    ]
    d0 = date(2026, 12, 1)
    middle_day = date(2026, 12, 2)
    last_day = date(2026, 12, 3)
    prices = []

    def add_price(product_id, price_date, finish, price_usd):
        quote = 5.0
        prices.append(
            (
                price_date,
                product_id,
                24587,
                finish,
                price_usd,
                price_usd * quote if price_usd is not None else None,
                quote,
                price_date,
            )
        )

    for finish, price_usd in (("A-foil", 8.0), ("Normal", 8.0)):
        add_price(1, d0, finish, price_usd)
    add_price(1, middle_day, "A-foil", 1000.0)
    add_price(1, last_day, "A-foil", 8.0)
    add_price(1, last_day, "Normal", 100.0)

    for product_id, price_usd in ((2, 5.0), (3, 4.0), (4, 4.0)):
        add_price(product_id, d0, "Normal", price_usd)
        add_price(product_id, last_day, "Normal", price_usd)

    add_price(5, d0, "Normal", 10.0)
    add_price(5, last_day, "Normal", None)
    add_price(6, d0, "Normal", 100.0)
    add_price(6, last_day, "Normal", 100.0)
    add_price(7, d0, "Normal", 100.0)
    add_price(7, last_day, "Normal", 100.0)
    add_price(8, d0, "Normal", 100.0)
    add_price(8, last_day, "Normal", 100.0)
    add_price(9, d0, "Normal", None)
    add_price(9, last_day, "Normal", 100.0)

    connection.executemany(
        "INSERT INTO dim_produto VALUES (?, ?, ?, ?, ?, ?, ?)", products
    )
    connection.executemany(
        "INSERT INTO fato_preco_diario VALUES (?, ?, ?, ?, ?, ?, ?, ?)", prices
    )
    return connection


def test_pergunta_4_rarity_shares_and_minimum_for_80_percent(monkeypatch, tmp_path):
    connection = _pergunta_4_database()
    monkeypatch.chdir(tmp_path)

    result = query_pergunta_4(connection)
    columns = [description[0] for description in result.description]
    rows = [dict(zip(columns, row)) for row in result.fetchall()]

    rarity_rows = [
        row for row in rows if row["resultado"] == "participacao_raridade"
    ]
    ranked_cards = [row for row in rows if row["resultado"] == "carta_80"]
    summary = next(row for row in rows if row["resultado"] == "resumo_80")
    shares = {row["raridade"]: row for row in rarity_rows}

    assert set(shares) == {"Common", "Rare"}
    assert shares["Common"]["valor_brl"] == pytest.approx(40.0)
    assert shares["Common"]["participacao_percentual"] == pytest.approx(
        40 / 105 * 100
    )
    assert shares["Rare"]["valor_brl"] == pytest.approx(65.0)
    assert shares["Rare"]["participacao_percentual"] == pytest.approx(
        65 / 105 * 100
    )
    assert sum(row["participacao_percentual"] for row in rarity_rows) == pytest.approx(
        100.0
    )

    assert summary["valor_total_brl"] == pytest.approx(105.0)
    assert summary["total_cartas_consideradas"] == 4
    assert summary["cartas_necessarias_80"] == 3
    assert [row["product_id"] for row in ranked_cards] == [1, 2, 3]
    assert [row["posicao_valor"] for row in ranked_cards] == [1, 2, 3]
    assert ranked_cards[-1]["percentual_acumulado"] == pytest.approx(
        85 / 105 * 100
    )

    connection.close()
