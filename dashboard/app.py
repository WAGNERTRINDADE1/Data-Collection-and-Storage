import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import streamlit as st

SOURCE_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_PATH) not in sys.path:
    sys.path.insert(0, str(SOURCE_PATH))

from tcg_pipeline.dashboard_data import (
    get_gold_database_path,
    get_limites_data,
    get_pergunta_1_data,
    get_pergunta_2_data,
    get_pergunta_4_data,
    missing_database_message,
    open_gold_database,
)


st.set_page_config(
    page_title="Perfect Order | Mercado de cartas",
    page_icon="📊",
    layout="wide",
)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
    :root {
        --ink: #20352d;
        --muted: #64766d;
        --line: #dce5df;
        --paper: #f5f8f5;
        --green: #2f7156;
        --coral: #c85e45;
        --gold: #c88b2f;
    }
    .stApp {
        background: linear-gradient(145deg, #f8faf7 0%, #edf3ef 100%);
        color: var(--ink);
        font-family: "DM Sans", "Avenir Next", sans-serif;
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem; }
    h1, h2, h3 { color: var(--ink); letter-spacing: 0; }
    h1 { font-weight: 700; }
    [data-testid="stMetric"] {
        background: rgba(255,255,255,.72);
        border: 1px solid var(--line);
        border-radius: 6px;
        padding: 14px 16px;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: var(--line);
        border-radius: 6px;
        background: rgba(255,255,255,.74);
    }
    div[data-testid="stRadio"] > label { color: var(--muted); }
    a { color: var(--green) !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _format_number(value: float | int | None, decimals: int = 2) -> str:
    if value is None:
        return "—"
    formatted = f"{value:,.{decimals}f}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def _format_money(value: float | int | None, currency: str) -> str:
    prefix = "R$" if currency == "BRL" else "US$"
    return "—" if value is None else f"{prefix} {_format_number(value)}"


def _format_percent(value: float | None) -> str:
    return "—" if value is None else f"{value:+.2f}%"


def _format_period(start_date: Any, end_date: Any) -> str:
    if start_date is None or end_date is None:
        return "Período indisponível"
    return f"{start_date:%d/%m/%Y} a {end_date:%d/%m/%Y}"


def _render_ranking(items: Sequence[dict[str, Any]], currency: str) -> None:
    if not items:
        st.info("Não há cartas neste ranking para o período disponível.")
        return

    component_labels = {
        "carta": "Carta",
        "câmbio": "Câmbio",
        "cruzado": "Cruzado",
    }
    for item in items:
        with st.container(border=True):
            image_column, detail_column, price_column = st.columns(
                [1.0, 4.2, 2.2], vertical_alignment="center"
            )
            with image_column:
                if item["image_url"]:
                    st.image(item["image_url"], width=92)
                else:
                    st.caption("Imagem indisponível")
            with detail_column:
                st.markdown(f"**{item['nome']}**")
                st.caption(
                    f"{item['raridade'] or 'Raridade não informada'}"
                    f" · {item['acabamento']}"
                )
                st.caption(
                    "Período da carta: "
                    f"{_format_period(item['data_inicial'], item['data_final'])}"
                )
                decomposition = "  ·  ".join(
                    f"{component_labels[part['componente']]} "
                    f"{_format_money(part['valor_brl'], 'BRL')} "
                    f"({_format_percent(part['percentual'])})"
                    for part in item["decomposicao_brl"]
                )
                st.caption(f"Decomposição em BRL: {decomposition}")
                with st.expander("Origem do dado"):
                    st.caption(f"Preço inicial · {item['data_inicial']}")
                    st.code(item["chave_raw_inicial"] or "Chave raw indisponível")
                    st.caption(f"Preço final · {item['data_final']}")
                    st.code(item["chave_raw_final"] or "Chave raw indisponível")
            with price_column:
                st.caption(
                    f"{_format_money(item['preco_inicial'], currency)}"
                    f"  →  {_format_money(item['preco_final'], currency)}"
                )
                st.metric(
                    "Variação percentual em BRL",
                    _format_percent(item["variacao_percentual_brl"]),
                    delta=_format_money(item["variacao_total"], currency),
                    delta_color="normal",
                )
                if item["url"]:
                    st.link_button("Página do produto", item["url"])


def _question_2_chart(rows: Sequence[dict[str, Any]]) -> go.Figure:
    labels = {
        "selados": "Selados · média",
        "cartas_double_rare_ou_superior": "Cartas Double Rare+ · soma",
    }
    colors = {"selados": "#2f7156", "cartas_double_rare_ou_superior": "#c85e45"}
    figure = go.Figure()
    for series in labels:
        series_rows = [row for row in rows if row["serie"] == series]
        figure.add_trace(
            go.Scatter(
                x=[row["data"] for row in series_rows],
                y=[row["indice_base_100"] for row in series_rows],
                mode="lines+markers",
                name=labels[series],
                line={"color": colors[series], "width": 3},
                marker={"size": 7},
                connectgaps=False,
                hovertemplate="%{x|%d/%m/%Y}<br>Índice: %{y:.2f}<extra>%{fullData.name}</extra>",
            )
        )
    figure.add_hline(y=100, line_dash="dot", line_color="#94a49b", opacity=0.8)
    figure.update_layout(
        height=390,
        margin={"l": 16, "r": 20, "t": 20, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.45)",
        font={"family": "DM Sans, sans-serif", "color": "#20352d"},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.12, "x": 0},
        xaxis={"title": None, "showgrid": False},
        yaxis={"title": "Índice (D0 = 100)", "gridcolor": "#dce5df"},
    )
    return figure


def _question_4_chart(rows: Sequence[dict[str, Any]]) -> go.Figure:
    palette = [
        "#2f7156",
        "#c85e45",
        "#c88b2f",
        "#547d9a",
        "#7d6b8f",
        "#83a47b",
        "#bb806f",
        "#62766b",
    ]
    figure = go.Figure()
    for index, row in enumerate(rows):
        percentage = row["participacao_percentual"]
        figure.add_trace(
            go.Bar(
                name=row["raridade"],
                x=[percentage],
                y=["Coleção"],
                orientation="h",
                marker_color=palette[index % len(palette)],
                hovertemplate=(
                    f"{row['raridade']}<br>%{{x:.2f}}% do valor"
                    "<extra></extra>"
                ),
            )
        )
    figure.update_layout(
        barmode="stack",
        height=190,
        margin={"l": 12, "r": 18, "t": 14, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.45)",
        font={"family": "DM Sans, sans-serif", "color": "#20352d"},
        legend={"orientation": "h", "y": -0.15, "x": 0},
        xaxis={"range": [0, 100], "ticksuffix": "%", "title": None},
        yaxis={"showticklabels": False, "showgrid": False, "title": None},
    )
    return figure


database_path = get_gold_database_path()
try:
    connection = open_gold_database(database_path)
except FileNotFoundError:
    st.title("Perfect Order")
    st.info(missing_database_message(database_path))
    st.stop()

currency = st.radio(
    "Moeda dos valores monetários",
    options=("BRL", "USD"),
    horizontal=True,
    help="Índices, percentuais e decomposição permanecem calculados em BRL.",
)

try:
    question_1 = get_pergunta_1_data(connection, currency=currency)
    question_2 = get_pergunta_2_data(connection)
    question_4 = get_pergunta_4_data(connection)
    data_limits = get_limites_data(connection)
finally:
    connection.close()

st.markdown("<small>POR · ME03 · groupId 24587</small>", unsafe_allow_html=True)
st.title("Perfect Order")
st.caption("Mercado e composição da coleção · perguntas 1, 2 e 4")

st.header("1 · Altas e baixas")
st.caption(
    f"Período: {_format_period(data_limits['data_inicial'], data_limits['data_final'])}. "
    f"Filtros: só cartas, sem Code Card e acima de US$ 1 em D0. "
    f"Preços exibidos em {currency}; percentuais e decomposição em BRL."
)
high_tab, low_tab = st.tabs(["Maiores altas", "Maiores baixas"])
with high_tab:
    _render_ranking(question_1["altas"], currency)
with low_tab:
    _render_ranking(question_1["baixas"], currency)

st.divider()
st.header("2 · Evolução dos índices")
sealed_cohort = next(
    (row["quantidade_coorte"] for row in question_2 if row["serie"] == "selados"),
    0,
)
card_cohort = next(
    (
        row["quantidade_coorte"]
        for row in question_2
        if row["serie"] == "cartas_double_rare_ou_superior"
    ),
    0,
)
st.caption(
    f"Período: {_format_period(data_limits['data_inicial'], data_limits['data_final'])}. "
    "Acabamento por produto fixado em D0: maior preço USD; empate pelo menor "
    "acabamento. Coortes fixas: "
    f"{sealed_cohort} selados e {card_cohort} cartas Double Rare+."
)
st.plotly_chart(_question_2_chart(question_2), width="stretch")

st.divider()
st.header("4 · Concentração por raridade")
st.caption(
    f"Período: {_format_period(data_limits['data_inicial'], data_limits['data_final'])}; "
    "valor medido no último dia. Acabamento por carta fixado em D0: maior "
    "preço USD; empate pelo menor acabamento. Coorte elegível em D0: "
    f"{question_4['coorte_d0']} cartas."
)
chart_column, count_column = st.columns([3.2, 1.0], vertical_alignment="center")
with chart_column:
    st.plotly_chart(
        _question_4_chart(question_4["participacao_por_raridade"]),
        width="stretch",
    )
with count_column:
    needed = question_4["cartas_necessarias_80"]
    total = question_4["total_cartas_consideradas"]
    st.metric("Cartas para alcançar 80%", "—" if needed is None else needed)
    st.caption(f"de {total} cartas com preço disponível no último dia")

st.divider()
with st.expander("Limites do dado", expanded=False):
    days = data_limits["dias_serie"]
    start_date = data_limits["data_inicial"]
    end_date = data_limits["data_final"]
    if days:
        st.write(
            f"Série curta: {days} dias observados, de "
            f"{start_date:%d/%m/%Y} a {end_date:%d/%m/%Y}."
        )
    else:
        st.write("Série curta: nenhum dia disponível no banco Gold.")
    st.write("Preço de mercado dos EUA em dólar, sem frete nem taxas.")
    st.write("PTAX é uma aproximação do câmbio aplicado aos preços.")
    st.write("Coletas antes das 20h UTC refletem os preços do dia anterior.")