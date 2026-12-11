import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import streamlit as st

SOURCE_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_PATH) not in sys.path:
    sys.path.insert(0, str(SOURCE_PATH))

DASHBOARD_PATH = Path(__file__).resolve().parent
if str(DASHBOARD_PATH) not in sys.path:
    sys.path.insert(0, str(DASHBOARD_PATH))

from estilo import aplicar_estilo
from tcg_pipeline.dashboard_data import (
    build_question_2_figure,
    build_question_4_figure,
    format_money,
    format_percent,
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
aplicar_estilo()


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
                    f"{format_money(part['valor_brl'], 'BRL')} "
                    f"({format_percent(part['percentual'])})"
                    for part in item["decomposicao_brl"]
                )
                st.caption(f"Decomposição em BRL: {decomposition}")
                with st.expander("Origem do dado"):
                    st.caption(f"Preço inicial · {item['data_inicial']}")
                    st.code(
                        item["chave_raw_inicial"] or "Chave raw indisponível",
                        wrap_lines=True,
                    )
                    st.caption(f"Preço final · {item['data_final']}")
                    st.code(
                        item["chave_raw_final"] or "Chave raw indisponível",
                        wrap_lines=True,
                    )
            with price_column:
                st.caption(
                    f"{format_money(item['preco_inicial'], currency)}"
                    f"  →  {format_money(item['preco_final'], currency)}"
                )
                st.metric(
                    "Variação percentual em BRL",
                    format_percent(item["variacao_percentual_brl"]),
                    delta=format_money(item["variacao_total"], currency),
                    delta_color="normal",
                )
                if item["url"]:
                    st.link_button("Página do produto", item["url"])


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
st.plotly_chart(build_question_2_figure(question_2), width="stretch")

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
        build_question_4_figure(question_4["participacao_por_raridade"]),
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
    st.write(
        "As datas são as da coleta em UTC. Coletas antes das 20h UTC refletem "
        "os preços da atualização do dia anterior do TCGCSV; nesta série, as "
        "execuções agendadas observadas ocorreram de madrugada, por isso cada "
        "data traz o preço do dia anterior (ver README)."
    )