from datetime import date

import duckdb
import pytest

from tcg_pipeline.queries import query_pergunta_3
from tcg_pipeline.turma import aplicar_coorte_p3
from tests.turma.test_selecao_turma import (
    colecao_row,
    produto_row,
    tabelas,
)

D1, D2 = date(2026, 12, 7), date(2026, 12, 8)
PTAX = {D1: 5.0, D2: 5.5}


def fato(group, product, day, usd, acabamento="Normal"):
    cotacao = PTAX[day]
    return {
        "data": day,
        "group_id": group,
        "product_id": product,
        "acabamento": acabamento,
        "market_price_usd": usd,
        "market_price_brl": None if usd is None else usd * cotacao,
        "cotacao_aplicada": cotacao,
        "data_ptax": day,
        "chave_silver": "k",
    }


def colecao_exemplo(group, n_cartas=10):
    """Metade das cartas de US$ 10 -> 12 e metade de US$ 20 -> 22."""
    linhas, produtos = [], []
    for product in range(1, n_cartas + 1):
        barata = product <= n_cartas // 2
        d1, d2 = (10.0, 12.0) if barata else (20.0, 22.0)
        produtos.append(produto_row(group, product))
        linhas += [fato(group, product, D1, d1), fato(group, product, D2, d2)]
    return linhas, produtos


def executar(tables, query):
    tables = aplicar_coorte_p3(tables)
    con = duckdb.connect(":memory:")
    for name, table in tables.items():
        con.register(name, table)
    try:
        cursor = query(con)
        colunas = [c[0] for c in cursor.description]
        return [dict(zip(colunas, row)) for row in cursor.fetchall()], tables
    finally:
        con.close()


def _exemplo():
    linhas_a, prod_a = colecao_exemplo(24587, 10)
    linhas_b, prod_b = colecao_exemplo(2, 9)
    return tabelas(
        linhas_a + linhas_b,
        prod_a + prod_b,
        [colecao_row(24587), colecao_row(2)],
    )


def test_pergunta_3_valores_indices_e_ptax_do_exemplo():
    resultado, tables = executar(_exemplo(), query_pergunta_3)

    assert {r["group_id"] for r in resultado} == {24587}  # a de 9 cartas não aparece
    d1, d2 = sorted(resultado, key=lambda r: r["data"])
    assert (d1["data"], d2["data"]) == (D1, D2)
    assert d1["valor_brl"] == pytest.approx(750.00)
    assert d2["valor_brl"] == pytest.approx(935.00)
    assert d1["valor_usd"] == pytest.approx(150.0)
    assert d2["valor_usd"] == pytest.approx(170.0)
    assert d1["indice_base_100"] == pytest.approx(100.0)
    assert round(d2["indice_base_100"], 2) == 124.67
    assert d1["ptax_cotacao"] == 5.0 and d2["ptax_cotacao"] == 5.5
    assert d1["indice_ptax_base_100"] == pytest.approx(100.0)
    assert d2["indice_ptax_base_100"] == pytest.approx(110.0)
    assert d1["cartas_coorte"] == d2["cartas_coorte"] == 10
    assert d1["cartas_fora_coorte"] == 0

    # a coleção de 9 cartas aparece com o motivo, para o dashboard
    dim = {r["group_id"]: r for r in tables["dim_colecao_turma"].to_pylist()}
    assert dim[2]["motivo_exclusao_p3"] == "menos de 10 cartas na coorte"
    assert dim[2]["situacao"] == "incluida"
    assert dim[24587]["motivo_exclusao_p3"] is None


def test_pergunta_3_exclui_code_card_e_cartas_fora_da_coorte():
    linhas, produtos = colecao_exemplo(7, 10)
    # carta 11: Code Card, cara; carta 12: sem preço no 2º dia (lacuna)
    produtos += [
        produto_row(7, 11, raridade="Code Card"),
        produto_row(7, 12),
    ]
    linhas += [
        fato(7, 11, D1, 500.0),
        fato(7, 11, D2, 500.0),
        fato(7, 12, D1, 300.0),
        fato(7, 12, D2, None),
    ]
    tables = tabelas(linhas, produtos, [colecao_row(7)])

    resultado, _ = executar(tables, query_pergunta_3)

    d1, d2 = sorted(resultado, key=lambda r: r["data"])
    assert d1["valor_brl"] == pytest.approx(750.00)  # sem Code Card nem a lacuna
    assert d2["valor_brl"] == pytest.approx(935.00)
    assert d1["cartas_coorte"] == 10
    assert d1["cartas_fora_coorte"] == 2


def test_pergunta_3_marca_a_colecao_do_aluno():
    linhas_a, prod_a = colecao_exemplo(24587, 10)
    linhas_b, prod_b = colecao_exemplo(3, 10)
    tables = tabelas(
        linhas_a + linhas_b, prod_a + prod_b, [colecao_row(24587), colecao_row(3)]
    )
    tables["dim_colecao_turma"] = tables["dim_colecao_turma"].set_column(
        4, "e_aluno", __import__("pyarrow").array([True, False])
    )

    resultado, _ = executar(tables, query_pergunta_3)

    por_grupo = {r["group_id"]: r["e_aluno"] for r in resultado}
    assert por_grupo == {24587: True, 3: False}
    assert {r["sigla"] for r in resultado} == {"G24587", "G3"}
