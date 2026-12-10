import sys
from datetime import date
from pathlib import Path

import duckdb
import pytest

SOURCE_PATH = Path(__file__).resolve().parents[2] / "src"
if str(SOURCE_PATH) not in sys.path:
    sys.path.insert(0, str(SOURCE_PATH))

from tcg_pipeline import dashboard_data
from tcg_pipeline.dashboard_data import (
    get_limites_data,
    get_pergunta_1_data,
    get_pergunta_2_data,
    get_pergunta_4_data,
    open_gold_database,
)


def _dashboard_database():
    connection = duckdb.connect(":memory:")
    connection.execute(
        """
        CREATE TABLE dim_produto (
            group_id BIGINT,
            product_id BIGINT,
            nome VARCHAR,
            tipo_produto VARCHAR,
            raridade VARCHAR,
            numero VARCHAR,
            image_url VARCHAR,
            url VARCHAR,
            categoria_selado VARCHAR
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
            data_ptax DATE,
            low_price_usd DOUBLE,
            mid_price_usd DOUBLE,
            high_price_usd DOUBLE,
            chave_raw VARCHAR
        )
        """
    )
    connection.execute("CREATE TABLE dim_data (data DATE)")

    products = [
        (
            24587,
            301,
            "Gaining card",
            "carta",
            "Common",
            "001/100",
            "https://example.invalid/301.jpg",
            "https://example.invalid/301",
            None,
        ),
        (
            24587,
            302,
            "Losing card",
            "carta",
            "Rare",
            "002/100",
            "https://example.invalid/302.jpg",
            "https://example.invalid/302",
            None,
        ),
        (
            24587,
            401,
            "Double Rare card",
            "carta",
            "Double Rare",
            "003/100",
            "https://example.invalid/401.jpg",
            "https://example.invalid/401",
            None,
        ),
        (
            24587,
            501,
            "Booster Box",
            "selado",
            None,
            None,
            "https://example.invalid/501.jpg",
            "https://example.invalid/501",
            "Booster Box",
        ),
    ]
    start = date(2026, 12, 1)
    end = date(2026, 12, 2)
    price_pairs = {
        301: (10.0, 12.0),
        302: (10.0, 8.0),
        401: (2.0, 2.2),
        501: (20.0, 22.0),
    }
    prices = []
    for product_id, (start_usd, end_usd) in price_pairs.items():
        for price_date, price_usd, quote in (
            (start, start_usd, 5.0),
            (end, end_usd, 5.5),
        ):
            prices.append(
                (
                    price_date,
                    product_id,
                    24587,
                    "Normal",
                    price_usd,
                    price_usd * quote,
                    quote,
                    price_date,
                    price_usd * 0.9,
                    price_usd,
                    price_usd * 1.1,
                    f"raw/{product_id}/{price_date.isoformat()}.json",
                )
            )

    connection.executemany(
        "INSERT INTO dim_produto VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", products
    )
    connection.executemany(
        "INSERT INTO fato_preco_diario VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        prices,
    )
    connection.executemany(
        "INSERT INTO dim_data VALUES (?)", [(start,), (end,)]
    )
    return connection


def test_database_path_default_override_and_missing_message(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GOLD_DB_PATH", raising=False)

    expected_default = Path(dashboard_data.__file__).resolve().parents[2] / "gold.duckdb"
    assert dashboard_data.get_gold_database_path() == expected_default

    configured_path = tmp_path / "custom.duckdb"
    monkeypatch.setenv("GOLD_DB_PATH", str(configured_path))
    assert dashboard_data.get_gold_database_path() == configured_path

    message = dashboard_data.missing_database_message(configured_path)
    assert "python -m tcg_pipeline.cli rebuild --responsavel" in message
    assert str(configured_path) in message


def test_open_gold_database_uses_read_only_mode(tmp_path):
    database_path = tmp_path / "gold.duckdb"
    writer = duckdb.connect(str(database_path))
    writer.execute("CREATE TABLE sample (value INTEGER)")
    writer.execute("INSERT INTO sample VALUES (42)")
    writer.close()

    connection = open_gold_database(database_path)
    assert connection.execute("SELECT value FROM sample").fetchone() == (42,)
    with pytest.raises(duckdb.Error):
        connection.execute("CREATE TABLE forbidden (value INTEGER)")
    connection.close()


def test_dashboard_data_functions_keep_brl_decomposition_and_indices():
    connection = _dashboard_database()

    brl = get_pergunta_1_data(connection, currency="BRL")
    usd = get_pergunta_1_data(connection, currency="USD")
    brl_high = brl["altas"][0]
    usd_high = usd["altas"][0]
    assert brl_high["nome"] == "Gaining card"
    assert brl_high["image_url"].endswith("301.jpg")
    assert brl_high["url"].endswith("/301")
    assert brl_high["chave_raw_inicial"] == "raw/301/2026-12-01.json"
    assert brl_high["chave_raw_final"] == "raw/301/2026-12-02.json"
    assert brl_high["preco_inicial"] == pytest.approx(50.0)
    assert brl_high["preco_final"] == pytest.approx(66.0)
    assert usd_high["preco_inicial"] == pytest.approx(10.0)
    assert usd_high["preco_final"] == pytest.approx(12.0)
    assert brl_high["variacao_percentual_brl"] == pytest.approx(32.0)
    assert usd_high["variacao_percentual_brl"] == pytest.approx(32.0)
    assert brl_high["decomposicao_brl"] == usd_high["decomposicao_brl"]
    assert [part["valor_brl"] for part in brl_high["decomposicao_brl"]] == [
        pytest.approx(10.0),
        pytest.approx(5.0),
        pytest.approx(1.0),
    ]
    assert brl["baixas"][0]["nome"] == "Losing card"

    question_2 = get_pergunta_2_data(connection)
    sealed_end = next(
        row
        for row in question_2
        if row["serie"] == "selados" and row["data"] == date(2026, 12, 2)
    )
    card_end = next(
        row
        for row in question_2
        if row["serie"] == "cartas_double_rare_ou_superior"
        and row["data"] == date(2026, 12, 2)
    )
    assert sealed_end["indice_base_100"] == pytest.approx(121.0)
    assert sealed_end["quantidade_coorte"] == 1
    assert card_end["indice_base_100"] == pytest.approx(121.0)
    assert card_end["quantidade_coorte"] == 1

    question_4 = get_pergunta_4_data(connection)
    assert sum(
        row["participacao_percentual"]
        for row in question_4["participacao_por_raridade"]
    ) == pytest.approx(100.0)
    assert question_4["total_cartas_consideradas"] == 3
    assert question_4["coorte_d0"] == 3
    assert question_4["cartas_necessarias_80"] is not None

    limits = get_limites_data(connection)
    assert limits["dias_serie"] == 2
    assert limits["data_inicial"] == date(2026, 12, 1)
    assert limits["data_final"] == date(2026, 12, 2)

    connection.close()


# --- Formatação e gráficos do dashboard -------------------------------------

from tcg_pipeline.dashboard_data import (  # noqa: E402
    build_question_2_figure,
    build_question_4_figure,
    format_money,
    format_percent,
)


@pytest.mark.parametrize(
    ("value", "currency", "expected"),
    [
        (0.79, "BRL", "R$ 0,79"),
        (-0.79, "BRL", "-R$ 0,79"),
        (-0.79, "USD", "-US$ 0,79"),
        (1234.5, "BRL", "R$ 1.234,50"),
        (-1234.5, "USD", "-US$ 1.234,50"),
        (-0.001, "BRL", "R$ 0,00"),
        (None, "BRL", "—"),
    ],
)
def test_format_money_puts_sign_before_currency(value, currency, expected):
    assert format_money(value, currency) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (-12.034, "-12,03%"),
        (32.0, "+32,00%"),
        (0.0, "+0,00%"),
        (-0.001, "+0,00%"),
        (None, "—"),
    ],
)
def test_format_percent_uses_decimal_comma(value, expected):
    assert format_percent(value) == expected


def test_question_2_chart_has_one_dd_mm_tick_per_day():
    rows = [
        {
            "serie": serie,
            "data": day,
            "indice_base_100": 100.0 + offset,
            "quantidade_coorte": 1,
        }
        for serie in ("selados", "cartas_double_rare_ou_superior")
        for offset, day in enumerate((date(2026, 12, 7), date(2026, 12, 8)))
    ]

    figure = build_question_2_figure(rows)

    assert figure.layout.xaxis.type == "date"
    assert figure.layout.xaxis.tickformat == "%d/%m"
    assert figure.layout.xaxis.dtick == 86_400_000
    assert figure.layout.xaxis.hoverformat == "%d/%m/%Y"


def test_question_4_chart_shows_all_rarities_and_sums_to_100():
    rows = [
        {"raridade": "Common", "participacao_percentual": 2.0},
        {"raridade": "Rare", "participacao_percentual": 40.004},
        {"raridade": "Double Rare", "participacao_percentual": 30.0},
        {"raridade": "Illustration Rare", "participacao_percentual": 27.99},
    ]

    figure = build_question_4_figure(rows)

    assert [trace.name for trace in figure.data] == [
        "Common",
        "Rare",
        "Double Rare",
        "Illustration Rare",
    ]
    assert all(trace.visible in (None, True) for trace in figure.data)
    assert sum(trace.x[0] for trace in figure.data) == pytest.approx(100.0)
    # Só segmentos acima de 3% mostram o percentual, com vírgula decimal.
    assert figure.data[0].text in (None, "", (""), [""])
    assert figure.data[1].text == "40,0%"
    assert figure.data[2].text == "30,0%"
    assert figure.data[3].text == "28,0%"


def test_dashboard_smoke_with_apptest(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest

    source = _dashboard_database()
    database_path = tmp_path / "gold.duckdb"
    source.execute(f"ATTACH '{database_path.as_posix()}' AS target")
    for table in ("dim_produto", "fato_preco_diario", "dim_data"):
        source.execute(f"CREATE TABLE target.{table} AS SELECT * FROM {table}")
    source.execute("DETACH target")
    source.close()
    monkeypatch.setenv("GOLD_DB_PATH", str(database_path))

    app_path = Path(__file__).resolve().parents[2] / "dashboard" / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=60).run()

    assert not app.exception
    values = [metric.value for metric in app.metric]
    deltas = [metric.delta for metric in app.metric]
    assert "+32,00%" in values
    assert "-12,00%" in values
    assert "-R$ 6,00" in deltas
    assert "R$ 16,00" in deltas
    texts = " ".join(element.value for element in app.markdown)
    assert (
        "As datas são as da coleta em UTC. Coletas antes das 20h UTC refletem "
        "os preços da atualização do dia anterior do TCGCSV; nesta série, as "
        "execuções agendadas observadas ocorreram de madrugada, por isso cada "
        "data traz o preço do dia anterior (ver README)."
    ) in texts
