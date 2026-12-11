from datetime import date

import duckdb
import pytest

from tcg_pipeline.queries import (
    query_coorte_p3_turma,
    query_pergunta_3,
    query_pergunta_4_turma,
    query_pergunta_5,
)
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


# ---------------------------------------------------------------- pergunta 4


def fato_brl(group, product, day, brl, acabamento="Normal"):
    """Linha de fato com PTAX constante de 5,00: o valor em reais é exato."""
    return {
        "data": day,
        "group_id": group,
        "product_id": product,
        "acabamento": acabamento,
        "market_price_usd": None if brl is None else brl / 5.0,
        "market_price_brl": brl,
        "cotacao_aplicada": 5.0,
        "data_ptax": day,
        "chave_silver": "k",
    }


def carta_p4(group, product, raridade, d1, d2):
    return (
        produto_row(group, product, raridade=raridade),
        [fato_brl(group, product, D1, d1), fato_brl(group, product, D2, d2)],
    )


def montar_p4(colecoes):
    """colecoes: {group_id: [(product_id, raridade, brl_d1, brl_d2), ...]}"""
    linhas, produtos = [], []
    for group, cartas in colecoes.items():
        for product, raridade, d1, d2 in cartas:
            produto, fato_linhas = carta_p4(group, product, raridade, d1, d2)
            produtos.append(produto)
            linhas += fato_linhas
    return tabelas(linhas, produtos, [colecao_row(g) for g in colecoes])


def por_colecao(resultado):
    saida = {}
    for r in resultado:
        saida.setdefault(r["group_id"], []).append(r)
    return saida


def test_pergunta_4_turma_participacoes_somam_100_e_contagem_para_80():
    tables = montar_p4(
        {
            1: [
                (1, "Rare", 50.0, 50.0),
                (2, "Common", 30.0, 30.0),
                (3, "Common", 10.0, 10.0),
                (4, "Common", 10.0, 10.0),
            ],
            2: [
                (1, "Rare", 70.0, 70.0),
                (2, "Uncommon", 20.0, 20.0),
                (3, "Common", 10.0, 10.0),
            ],
        }
    )

    resultado, _ = executar(tables, query_pergunta_4_turma)

    grupos = por_colecao(resultado)
    um = {r["raridade"]: r for r in grupos[1]}
    assert um["Rare"]["participacao_percentual"] == pytest.approx(50.0)
    assert um["Common"]["participacao_percentual"] == pytest.approx(50.0)
    assert um["Rare"]["valor_brl"] == pytest.approx(50.0)
    assert um["Common"]["cartas_raridade"] == 3
    assert {r["cartas_necessarias_80"] for r in grupos[1]} == {2}
    assert {r["total_cartas_consideradas"] for r in grupos[1]} == {4}
    dois = {r["raridade"]: r for r in grupos[2]}
    assert dois["Rare"]["participacao_percentual"] == pytest.approx(70.0)
    assert dois["Uncommon"]["participacao_percentual"] == pytest.approx(20.0)
    assert {r["cartas_necessarias_80"] for r in grupos[2]} == {2}  # 70 + 20 >= 80
    for grupo in grupos.values():
        assert sum(r["participacao_percentual"] for r in grupo) == pytest.approx(100.0)
    assert {r["sigla"] for r in grupos[1]} == {"G1"}


def test_pergunta_4_turma_conta_cartas_fora_e_exclui_code_card():
    tables = montar_p4(
        {
            1: [
                (1, "Rare", 50.0, 50.0),
                (2, "Common", 30.0, 30.0),
                (3, "Code Card", 900.0, 900.0),  # excluída pela regra, não é "fora"
                (4, "Common", 10.0, None),  # último dia sem preço
                (5, None, 10.0, 10.0),  # sem raridade
                (6, "Common", None, 10.0),  # sem preço em D0: sem acabamento fixado
            ],
        }
    )

    resultado, _ = executar(tables, query_pergunta_4_turma)

    assert {r["raridade"] for r in resultado} == {"Rare", "Common"}
    assert {r["total_cartas_consideradas"] for r in resultado} == {2}
    assert {r["cartas_fora"] for r in resultado} == {3}
    total = sum(r["valor_brl"] for r in resultado)
    assert total == pytest.approx(80.0)  # nem Code Card nem as cartas fora
    assert {r["cartas_necessarias_80"] for r in resultado} == {2}


def test_pergunta_4_turma_nao_usa_a_coorte_da_pergunta_3():
    # 9 cartas: fora da pergunta 3 (coorte mínima), mas presente na pergunta 4
    tables = montar_p4(
        {3: [(p, "Common", 10.0, 10.0) for p in range(1, 10)]}
    )

    resultado, tabelas_ = executar(tables, query_pergunta_4_turma)

    assert [(r["group_id"], r["raridade"]) for r in resultado] == [(3, "Common")]
    assert resultado[0]["participacao_percentual"] == pytest.approx(100.0)
    assert resultado[0]["total_cartas_consideradas"] == 9
    assert tabelas_["dim_colecao_turma"].to_pylist()[0]["motivo_exclusao_p3"]


# ---------------------------------------------------------------- pergunta 5

DIAS = {d: date(2026, 12, d) for d in range(7, 12)}


def fato_usd(group, product, dia, usd, acabamento="Normal"):
    """PTAX constante de 5,00: o valor em reais é o dólar vezes 5."""
    return {
        "data": DIAS[dia],
        "group_id": group,
        "product_id": product,
        "acabamento": acabamento,
        "market_price_usd": usd,
        "market_price_brl": None if usd is None else usd * 5.0,
        "cotacao_aplicada": 5.0,
        "data_ptax": DIAS[dia],
        "chave_silver": "k",
    }


def montar_p5(cartas, group=1, raridade="Common"):
    """cartas: {product_id: {dia: usd}} ou {product_id: (raridade, {dia: usd})}."""
    linhas, produtos = [], []
    for product, serie in cartas.items():
        rar = raridade
        if isinstance(serie, tuple):
            rar, serie = serie
        produtos.append(produto_row(group, product, raridade=rar))
        linhas += [fato_usd(group, product, dia, usd) for dia, usd in serie.items()]
    return tabelas(linhas, produtos, [colecao_row(group)])


def test_pergunta_5_retorno_e_volatilidade_do_exemplo():
    tables = montar_p5(
        {
            1: {7: 6.00, 8: 6.60, 9: 6.60},
            2: {7: 4.00, 8: 8.00, 9: 8.00},  # US$ 4 em D0
            3: {7: 6.00, 8: 6.60, 9: None},  # 2 observações
        }
    )

    resultado, _ = executar(tables, query_pergunta_5)

    assert [r["product_id"] for r in resultado] == [1]
    carta = resultado[0]
    assert carta["group_id"] == 1 and carta["acabamento"] == "Normal"
    assert carta["retorno_brl"] == pytest.approx(10.0)
    assert carta["retornos_diarios"] == 2
    assert carta["volatilidade_brl"] == pytest.approx(7.0711, abs=1e-3)
    assert round(carta["volatilidade_brl"], 2) == 7.07
    assert carta["observacoes"] == 3
    # valores em dólar para a opção de consulta em USD
    assert carta["preco_inicial_usd"] == pytest.approx(6.0)
    assert carta["preco_final_usd"] == pytest.approx(6.6)
    assert carta["retorno_usd"] == pytest.approx(10.0)
    assert carta["volatilidade_usd"] == pytest.approx(7.0711, abs=1e-3)
    # dados para imagem e link
    assert carta["image_url"] and carta["url"] and carta["nome"]
    assert carta["sigla"] == "G1"


def test_pergunta_5_exclui_carta_de_4_dolares_e_carta_com_2_observacoes():
    tables = montar_p5(
        {
            1: {7: 6.00, 8: 6.60, 9: 6.60},
            2: {7: 4.00, 8: 8.00, 9: 8.00},
            3: {7: 6.00, 8: 6.60, 9: None},
            4: {7: 5.00, 8: 9.00, 9: 9.00},  # exatamente US$ 5: não é "acima"
        }
    )

    resultado, _ = executar(tables, query_pergunta_5)

    assert {r["product_id"] for r in resultado} == {1}


def test_pergunta_5_nao_atravessa_lacuna_nos_retornos_diarios():
    tables = montar_p5(
        {
            # 07, 09, 10, 11: sem 08/12. Retornos só em 09->10 e 10->11
            1: {7: 6.0, 9: 9.0, 10: 9.9, 11: 9.9},
            # 07, 09, 10: 3 observações, mas só 1 retorno diário (09->10)
            2: {7: 6.0, 9: 9.0, 10: 9.9},
            # 07, 08, 09 sem lacuna, de controle
            3: {7: 6.0, 8: 6.6, 9: 7.26},
        }
    )

    resultado, _ = executar(tables, query_pergunta_5)

    por_carta = {r["product_id"]: r for r in resultado}
    assert set(por_carta) == {1, 3}  # a 2 tem só 1 retorno diário
    assert por_carta[1]["observacoes"] == 4
    assert por_carta[1]["retornos_diarios"] == 2  # o salto 07->09 não conta
    assert por_carta[1]["retorno_brl"] == pytest.approx(65.0)  # 9.9 / 6.0 - 1
    assert por_carta[1]["volatilidade_brl"] == pytest.approx(7.0711, abs=1e-3)
    assert por_carta[3]["retornos_diarios"] == 2


def test_pergunta_5_mantem_code_card():
    tables = montar_p5(
        {
            1: {7: 6.00, 8: 6.60, 9: 6.60},
            2: ("Code Card", {7: 20.0, 8: 22.0, 9: 22.0}),
        }
    )

    resultado, _ = executar(tables, query_pergunta_5)

    assert {r["product_id"] for r in resultado} == {1, 2}
    # a mesma Code Card fica fora da coorte da pergunta 3
    con = duckdb.connect(":memory:")
    for name, table in aplicar_coorte_p3(tables).items():
        con.register(name, table)
    assert dict(query_coorte_p3_turma(con).fetchall()) == {1: 1}
    con.close()
