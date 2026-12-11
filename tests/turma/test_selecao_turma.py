from datetime import date

import duckdb
import pyarrow as pa

from tcg_pipeline.queries import query_selecao_turma
from tcg_pipeline.turma import (
    COLECAO_SCHEMA,
    FATO_SCHEMA,
    PRODUTO_SCHEMA,
    aplicar_coorte_p3,
)

D1, D2, D3 = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)


def fato_row(group, product, acabamento, day, price):
    return {
        "data": day,
        "group_id": group,
        "product_id": product,
        "acabamento": acabamento,
        "market_price_usd": price,
        "market_price_brl": None if price is None else price * 5,
        "cotacao_aplicada": 5.0,
        "data_ptax": day,
        "chave_silver": "k",
    }


def produto_row(group, product, tipo="carta", raridade="Common"):
    return {
        "group_id": group,
        "product_id": product,
        "nome": f"P{product}",
        "tipo_produto": tipo,
        "raridade": raridade,
        "numero": str(product),
        "image_url": "i",
        "url": "u",
    }


def colecao_row(group, situacao="incluida"):
    return {
        "group_id": group,
        "sigla": f"G{group}",
        "nome": f"Col {group}",
        "data_lancamento": None,
        "e_aluno": False,
        "datas_na_janela": 2,
        "situacao": situacao,
        "motivo_exclusao": None,
        "cartas_coorte_p3": None,
        "motivo_exclusao_p3": None,
    }


def tabelas(fato, produto, colecao):
    return {
        "fato_preco_turma": pa.Table.from_pylist(fato, schema=FATO_SCHEMA),
        "dim_produto_turma": pa.Table.from_pylist(produto, schema=PRODUTO_SCHEMA),
        "dim_colecao_turma": pa.Table.from_pylist(colecao, schema=COLECAO_SCHEMA),
    }


def selecao(tables):
    con = duckdb.connect(":memory:")
    for name, table in tables.items():
        con.register(name, table)
    try:
        return query_selecao_turma(con).fetchall()
    finally:
        con.close()


def test_selecao_turma_fixa_acabamento_de_maior_preco_em_d0():
    fato = [
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 1, "Holofoil", D1, 12.0),
        # depois de D0 o Normal fica mais caro, mas a escolha não muda
        fato_row(1, 1, "Normal", D2, 50.0),
        fato_row(1, 1, "Holofoil", D2, 12.0),
    ]
    tables = tabelas(fato, [produto_row(1, 1)], [colecao_row(1)])

    assert selecao(tables) == [(1, 1, "Holofoil")]


def test_selecao_turma_empate_usa_menor_acabamento():
    fato = [
        fato_row(1, 1, "Reverse Holofoil", D1, 10.0),
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 1, "Normal", D2, 10.0),
    ]
    tables = tabelas(fato, [produto_row(1, 1)], [colecao_row(1)])

    assert selecao(tables) == [(1, 1, "Normal")]


def test_selecao_turma_usa_d0_proprio_de_cada_colecao():
    fato = [
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 1, "Holofoil", D1, 9.0),
        # coleção 2 começa em D2; em D1 ela nem tem linha
        fato_row(2, 1, "Normal", D2, 5.0),
        fato_row(2, 1, "Holofoil", D2, 8.0),
    ]
    tables = tabelas(
        fato, [produto_row(1, 1), produto_row(2, 1)], [colecao_row(1), colecao_row(2)]
    )

    assert selecao(tables) == [(1, 1, "Normal"), (2, 1, "Holofoil")]


def test_selecao_turma_selado_fica_fora():
    fato = [
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 2, "Normal", D1, 99.0),
    ]
    produtos = [produto_row(1, 1), produto_row(1, 2, tipo="selado")]
    tables = tabelas(fato, produtos, [colecao_row(1)])

    assert selecao(tables) == [(1, 1, "Normal")]


def test_selecao_turma_carta_sem_preco_em_d0_sai():
    fato = [
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 2, "Normal", D1, None),
        fato_row(1, 2, "Normal", D2, 20.0),  # preço só depois de D0
    ]
    tables = tabelas(fato, [produto_row(1, 1), produto_row(1, 2)], [colecao_row(1)])

    assert selecao(tables) == [(1, 1, "Normal")]


def _colecao_cheia(group, n_cartas, *, code_card=0, sem_preco_em_d2=0):
    fato, produtos = [], []
    for product in range(1, n_cartas + 1):
        raridade = "Code Card" if product <= code_card else "Common"
        produtos.append(produto_row(group, product, raridade=raridade))
        fato.append(fato_row(group, product, "Normal", D1, 10.0))
        preco_d2 = None if product > n_cartas - sem_preco_em_d2 else 11.0
        fato.append(fato_row(group, product, "Normal", D2, preco_d2))
    return fato, produtos


def test_coorte_minima_tira_so_da_pergunta_3_a_colecao_com_menos_de_10_cartas():
    fato_a, prod_a = _colecao_cheia(1, 9)
    fato_b, prod_b = _colecao_cheia(2, 10)
    fato_c, prod_c = _colecao_cheia(3, 11, code_card=2)  # 9 sem Code Card
    fato_d, prod_d = _colecao_cheia(4, 11, sem_preco_em_d2=2)  # 9 com preço em todas as datas
    tables = tabelas(
        fato_a + fato_b + fato_c + fato_d,
        prod_a + prod_b + prod_c + prod_d,
        [colecao_row(g) for g in (1, 2, 3, 4)] + [colecao_row(5, "excluida")],
    )

    result = aplicar_coorte_p3(tables)

    linhas = {r["group_id"]: r for r in result["dim_colecao_turma"].to_pylist()}
    assert linhas[1]["cartas_coorte_p3"] == 9
    assert linhas[1]["motivo_exclusao_p3"] == "menos de 10 cartas na coorte"
    assert linhas[1]["situacao"] == "incluida"  # segue nas perguntas 4 e 5
    assert linhas[2]["cartas_coorte_p3"] == 10
    assert linhas[2]["motivo_exclusao_p3"] is None
    assert linhas[3]["cartas_coorte_p3"] == 9
    assert linhas[3]["motivo_exclusao_p3"] is not None
    assert linhas[4]["cartas_coorte_p3"] == 9
    assert linhas[4]["motivo_exclusao_p3"] is not None
    # coleção excluída da turma não tem coorte
    assert linhas[5]["cartas_coorte_p3"] is None
    assert linhas[5]["motivo_exclusao_p3"] is None
    # a fato (perguntas 4 e 5) não perde linhas da coleção pequena
    assert result["fato_preco_turma"].num_rows == tables["fato_preco_turma"].num_rows
