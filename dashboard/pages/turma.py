import sys
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[2]
for caminho in (RAIZ / "src", RAIZ / "dashboard"):
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))

from estilo import aplicar_estilo
from tcg_pipeline.dashboard_data import format_money, format_percent
from tcg_pipeline.turma_dashboard_data import (
    build_question_3_figure,
    build_question_4_turma_figure,
    build_question_5_figure,
    collection_colors,
    build_turma_avisos,
    get_turma_database_path,
    get_turma_limites_data,
    get_turma_pergunta_3_data,
    get_turma_pergunta_4_data,
    get_turma_pergunta_5_data,
    open_turma_database,
)

st.set_page_config(
    page_title="Turma | Mercado de cartas",
    page_icon="📊",
    layout="wide",
)
aplicar_estilo()

database_path = get_turma_database_path()
try:
    connection = open_turma_database(database_path)
except FileNotFoundError:
    st.title("Turma")
    # Sem o caminho local: só a orientação.
    st.warning(
        "Não encontrei o banco da turma. Rode "
        "`python -m tcg_pipeline.cli rebuild --responsavel ...` e tente novamente."
    )
    st.stop()

currency = st.radio(
    "Moeda dos valores monetários",
    options=("BRL", "USD"),
    horizontal=True,
    help="Os percentuais da pergunta 4 não mudam com a moeda; na pergunta 3 "
    "o índice do conjunto fixo de cartas é calculado na moeda escolhida e a PTAX segue em base 100.",
)

try:
    question_3 = get_turma_pergunta_3_data(connection, currency)
    question_4 = get_turma_pergunta_4_data(connection, currency)
    question_5 = get_turma_pergunta_5_data(connection, currency)
    limits = get_turma_limites_data(connection)
finally:
    connection.close()

avisos = build_turma_avisos(limits)
# Mesma cor por coleção nas perguntas 3 e 5, mesmo que só parte delas apareça.
colors = collection_colors(c["group_id"] for c in limits["colecoes"])

st.markdown("<small>Turma · coleções com silver publicada</small>", unsafe_allow_html=True)
st.title("Turma")
st.caption(
    "Perguntas 3, 4 por coleção e 5 · a coleção do aluno (POR) aparece destacada. "
    f"Janela: {limits['data_inicial']:%d/%m/%Y} a {limits['data_final']:%d/%m/%Y}."
)

st.header("3 · Valor e índice do conjunto fixo de cartas por coleção")
st.caption(
    "Soma de um exemplar de cada carta do conjunto fixo (cartas com preço em todas as "
    "datas da coleção, sem Code Card), com índice base 100 no primeiro dia da "
    "coleção. A PTAX (venda) tem base 100 no primeiro dia da janela."
)
if question_3:
    st.plotly_chart(build_question_3_figure(question_3, currency, colors), width="stretch")
else:
    st.info("Nenhuma coleção tem o mínimo de 10 cartas no conjunto fixo para esta pergunta.")

st.divider()
st.header("4 · Concentração por raridade, por coleção")
st.caption(
    "Participação de cada raridade no valor do último dia de cada coleção. Ao "
    "lado do nome: cartas necessárias para alcançar 80% do valor e cartas que "
    "ficaram fora por falta de preço ou de raridade (sem Code Card)."
)
if question_4:
    st.plotly_chart(build_question_4_turma_figure(question_4, currency), width="stretch")
else:
    st.info("Nenhuma coleção tem cartas com raridade e preço no último dia.")

st.divider()
st.header("5 · Risco × retorno das cartas")
st.caption(
    "Cartas acima de US$ 5 em D0, no acabamento fixado em D0, com 3 ou mais "
    "observações e 2 ou mais retornos diários. Volatilidade: desvio-padrão "
    f"amostral dos retornos diários, em {currency}."
)
st.caption(avisos["pergunta_5"])
figure_5 = build_question_5_figure(question_5, currency, colors)
if figure_5 is None:
    st.info(
        "Nenhuma carta atende às regras da pergunta 5 com os dados atuais "
        "(preço acima de US$ 5 em D0, 3 observações e 2 retornos diários)."
    )
else:
    st.plotly_chart(figure_5, width="stretch")
    table = pd.DataFrame(
        {
            "Coleção": [r["sigla"] for r in question_5],
            "Carta": [r["nome"] for r in question_5],
            "Imagem": [r["image_url"] for r in question_5],
            "Página": [r["url"] for r in question_5],
            "Retorno": [format_percent(r["retorno"]) for r in question_5],
            "Volatilidade": [format_percent(r["volatilidade"]) for r in question_5],
            "Preço final": [
                format_money(r["preco_final_usd"], "USD") for r in question_5
            ],
        }
    )
    with st.expander(f"Cartas do gráfico ({len(table)}) · imagem e página do produto"):
        st.dataframe(
            table,
            hide_index=True,
            column_config={
                "Imagem": st.column_config.ImageColumn("Imagem"),
                "Página": st.column_config.LinkColumn("Página", display_text="TCGplayer"),
            },
        )

st.divider()
st.header("Limites do dado da turma")
st.write(avisos["janela"])
for titulo, linhas in (
    ("Datas por coleção", avisos["colecoes"]),
    ("Coleções excluídas da turma", avisos["excluidas"]),
    ("Coleções fora só da pergunta 3", avisos["fora_pergunta_3"]),
):
    if linhas:
        st.markdown(f"**{titulo}**")
        st.markdown("\n".join(f"- {linha}" for linha in linhas))
for aviso in avisos["avisos"]:
    st.write(aviso)
