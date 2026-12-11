from datetime import date

import duckdb
import pyarrow as pa
import pytest

from tcg_pipeline import turma_dashboard_data as dados
from tcg_pipeline.turma import aplicar_coorte_p3
from tcg_pipeline.turma_dashboard_data import (
    build_question_3_figure,
    build_question_4_turma_figure,
    build_question_5_figure,
    get_turma_limites_data,
    get_turma_pergunta_3_data,
    get_turma_pergunta_4_data,
    get_turma_pergunta_5_data,
    open_turma_database,
)
from tests.turma.test_selecao_turma import colecao_row, produto_row, tabelas

DIAS = {7: date(2026, 12, 7), 8: date(2026, 12, 8), 9: date(2026, 12, 9)}
PTAX = {7: 5.0, 8: 5.5, 9: 5.5}
FATOR = {7: 1.0, 8: 1.1, 9: 1.1}


def _colecao(group, n_cartas, sigla):
    produtos, fato = [], []
    for p in range(1, n_cartas + 1):
        produto = produto_row(group, p, raridade="Rare" if p % 2 else "Common")
        produto["image_url"] = f"https://exemplo.invalid/{group}/{p}.jpg"
        produto["url"] = f"https://exemplo.invalid/{group}/{p}"
        produtos.append(produto)
        for dia in (7, 8, 9):
            usd = (10.0 + p) * FATOR[dia]
            fato.append(
                {
                    "data": DIAS[dia],
                    "group_id": group,
                    "product_id": p,
                    "acabamento": "Normal",
                    "market_price_usd": usd,
                    "market_price_brl": usd * PTAX[dia],
                    "cotacao_aplicada": PTAX[dia],
                    "data_ptax": DIAS[dia],
                    "chave_silver": "k",
                }
            )
    linha = colecao_row(group)
    linha["sigla"] = sigla
    linha["nome"] = f"Coleção {sigla}"
    linha["e_aluno"] = group == 24587
    linha["datas_na_janela"] = 3
    return produtos, fato, linha


def turma_duckdb_sintetico(path, *, com_cartas_p5=True):
    """POR e 22222 com 10 cartas; 33333 com 9 (fora da P3); 44444 excluída."""
    produtos, fato, colecoes = [], [], []
    for group, n, sigla in ((24587, 10, "POR"), (22222, 10, "AAA"), (33333, 9, "BBB")):
        p, f, c = _colecao(group, n, sigla)
        if not com_cartas_p5:
            for linha in f:  # tudo abaixo de US$ 5: nenhuma carta elegível
                linha["market_price_usd"] = 1.0
                linha["market_price_brl"] = 1.0 * linha["cotacao_aplicada"]
        produtos += p
        fato += f
        colecoes.append(c)
    excluida = colecao_row(44444, "excluida")
    excluida.update(
        sigla="CCC", nome="Coleção CCC", datas_na_janela=1,
        motivo_exclusao="menos de 2 datas na janela",
    )
    colecoes.append(excluida)
    tables = aplicar_coorte_p3(tabelas(fato, produtos, colecoes))
    con = duckdb.connect(str(path))
    for nome, tabela in tables.items():
        con.register("t", tabela)
        con.execute(f'CREATE TABLE "{nome}" AS SELECT * FROM t')
        con.unregister("t")
    con.close()
    return path


@pytest.fixture
def banco(tmp_path):
    caminho = turma_duckdb_sintetico(tmp_path / "turma.duckdb")
    con = open_turma_database(caminho)
    yield con
    con.close()


def test_turma_database_abre_somente_leitura_e_avisa_quando_falta(tmp_path, monkeypatch):
    ausente = tmp_path / "nao_existe.duckdb"
    with pytest.raises(FileNotFoundError, match="rebuild"):
        open_turma_database(ausente)
    assert "rebuild" in dados.missing_turma_message(ausente)

    monkeypatch.setenv("TURMA_DB_PATH", str(tmp_path / "x.duckdb"))
    assert dados.get_turma_database_path() == (tmp_path / "x.duckdb").resolve()
    monkeypatch.delenv("TURMA_DB_PATH")
    assert dados.get_turma_database_path().name == "turma.duckdb"

    caminho = turma_duckdb_sintetico(tmp_path / "turma.duckdb")
    con = open_turma_database(caminho)
    try:
        with pytest.raises(duckdb.Error):
            con.execute("CREATE TABLE nova AS SELECT 1")
    finally:
        con.close()


def test_turma_dados_das_tres_perguntas_e_dos_limites(banco):
    p3 = get_turma_pergunta_3_data(banco)
    assert {r["sigla"] for r in p3} == {"POR", "AAA"}  # BBB (9 cartas) fica fora
    por = sorted((r for r in p3 if r["sigla"] == "POR"), key=lambda r: r["data"])
    assert por[0]["indice"] == pytest.approx(100.0)
    assert por[1]["indice"] == pytest.approx(121.0)  # dólar +10% e PTAX +10%
    assert por[1]["indice_ptax_base_100"] == pytest.approx(110.0)
    assert por[0]["valor"] == pytest.approx(por[0]["valor_brl"])
    p3_usd = get_turma_pergunta_3_data(banco, "USD")
    por_usd = sorted((r for r in p3_usd if r["sigla"] == "POR"), key=lambda r: r["data"])
    assert por_usd[0]["valor"] == pytest.approx(por_usd[0]["valor_usd"])
    assert por_usd[1]["indice"] == pytest.approx(110.0)  # USD subiu 10%
    assert por_usd[1]["indice_ptax_base_100"] == pytest.approx(110.0)

    p4 = get_turma_pergunta_4_data(banco)
    assert {r["sigla"] for r in p4} == {"POR", "AAA", "BBB"}  # BBB segue na P4
    for sigla in ("POR", "AAA", "BBB"):
        assert sum(r["participacao_percentual"] for r in p4 if r["sigla"] == sigla) == pytest.approx(100.0)
    assert get_turma_pergunta_4_data(banco, "USD")[0]["valor"] == pytest.approx(
        get_turma_pergunta_4_data(banco, "USD")[0]["valor_usd"]
    )

    p5 = get_turma_pergunta_5_data(banco)
    assert len(p5) == 29 and all(r["image_url"] and r["url"] for r in p5)
    assert p5[0]["retorno"] == pytest.approx(p5[0]["retorno_brl"])
    assert get_turma_pergunta_5_data(banco, "USD")[0]["retorno"] == pytest.approx(
        get_turma_pergunta_5_data(banco, "USD")[0]["retorno_usd"]
    )

    limites = get_turma_limites_data(banco)
    assert (limites["data_inicial"], limites["data_final"]) == (DIAS[7], DIAS[9])
    assert {c["sigla"]: c["datas_na_janela"] for c in limites["colecoes"]} == {
        "POR": 3, "AAA": 3, "BBB": 3, "CCC": 1,
    }
    assert limites["excluidas"] == [
        {"group_id": 44444, "sigla": "CCC", "motivo": "menos de 2 datas na janela"}
    ]
    assert limites["fora_da_pergunta_3"] == [
        {"group_id": 33333, "sigla": "BBB", "motivo": "menos de 10 cartas na coorte"}
    ]


def test_figura_pergunta_3_destaca_a_por_e_inclui_ptax(banco):
    figura = build_question_3_figure(get_turma_pergunta_3_data(banco))

    nomes = [t.name for t in figura.data]
    assert "POR" in nomes and "AAA" in nomes
    assert any(n.startswith("PTAX") for n in nomes)
    por = next(t for t in figura.data if t.name == "POR")
    outra = next(t for t in figura.data if t.name == "AAA")
    ptax = next(t for t in figura.data if t.name.startswith("PTAX"))
    assert por.line.width > outra.line.width
    assert por.line.color != outra.line.color
    assert list(ptax.y) == pytest.approx([100.0, 110.0, 110.0])
    assert ptax.line.dash == "dash"


def test_figura_pergunta_4_turma_soma_100_e_nenhuma_raridade_oculta(banco):
    rows = get_turma_pergunta_4_data(banco)
    figura = build_question_4_turma_figure(rows)

    assert {t.name for t in figura.data} == {"Rare", "Common"}
    assert all(t.visible is True for t in figura.data)
    assert figura.layout.barmode == "stack"
    categorias = {y for t in figura.data for y in t.y}
    assert len(categorias) == 3
    for categoria in categorias:
        soma = sum(x for t in figura.data for x, y in zip(t.x, t.y) if y == categoria)
        assert soma == pytest.approx(100.0)
    por = next(c for c in categorias if "POR" in c)
    assert "<b>" in por and "cartas p/ 80%" in por and "fora" in por
    assert all("<b>" not in c for c in categorias if "POR" not in c)


def test_figura_pergunta_5_cor_por_colecao_e_imagem_no_cursor(banco):
    rows = get_turma_pergunta_5_data(banco)
    figura = build_question_5_figure(rows)

    assert {t.name for t in figura.data} == {"POR", "AAA", "BBB"}
    cores = {t.name: t.marker.color for t in figura.data}
    assert len(set(cores.values())) == 3
    for traco in figura.data:
        for nome, imagem, url in traco.customdata:
            assert imagem.startswith("https://") and url.startswith("https://") and nome
    assert sum(len(t.x) for t in figura.data) == 29
    assert build_question_5_figure([]) is None


# ------------------------------------------------- paleta da pergunta 4 (fix T-41)

QUINZE_RARIDADES = [
    "Common", "Uncommon", "Rare", "Double Rare", "Ultra Rare",
    "Illustration Rare", "Special Illustration Rare", "Hyper Rare",
    "Mega Hyper Rare", "ACE SPEC Rare", "Black White Rare", "Promo",
    "Shiny Rare", "Radiant Rare", "Amazing Rare",
]


def _linhas_p4(raridades, siglas=("POR", "AAA")):
    linhas = []
    for sigla in siglas:
        for raridade in raridades:
            linhas.append(
                {
                    "sigla": sigla,
                    "e_aluno": sigla == "POR",
                    "raridade": raridade,
                    "participacao_percentual": 100.0 / len(raridades),
                    "valor": 10.0,
                    "cartas_raridade": 1,
                    "cartas_necessarias_80": 3,
                    "cartas_fora": 0,
                }
            )
    return linhas


def test_paleta_pergunta_4_nao_repete_cor_entre_15_raridades():
    from tcg_pipeline.turma_dashboard_data import rarity_colors

    cores = rarity_colors(QUINZE_RARIDADES)

    assert set(cores) == set(QUINZE_RARIDADES)
    assert len(set(cores.values())) == 15  # nenhuma cor repetida
    assert rarity_colors(list(reversed(QUINZE_RARIDADES))) == cores  # ordem estável
    # a cor de uma raridade não muda se só parte do conjunto aparece
    assert rarity_colors(["Uncommon", "Black White Rare"])["Uncommon"] == cores["Uncommon"]
    mais = [f"Raridade nova {i}" for i in range(30)]
    todas = rarity_colors(QUINZE_RARIDADES + mais)
    assert len(set(todas.values())) == 45  # mesmo acima do tamanho da paleta


def test_figura_pergunta_4_turma_usa_cor_distinta_por_raridade_e_legenda_completa():
    figura = build_question_4_turma_figure(_linhas_p4(QUINZE_RARIDADES))

    cores = [t.marker.color for t in figura.data]
    assert len(cores) == 15 and len(set(cores)) == 15
    assert {t.name for t in figura.data} == set(QUINZE_RARIDADES)
    assert all(t.showlegend is not False for t in figura.data)
    # a mesma raridade tem a mesma cor com outro subconjunto de coleções
    outra = build_question_4_turma_figure(_linhas_p4(QUINZE_RARIDADES, siglas=("ZZZ",)))
    assert {t.name: t.marker.color for t in outra.data} == {
        t.name: t.marker.color for t in figura.data
    }
    # a POR segue em destaque nos rótulos
    assert any("<b>POR</b>" in y for t in figura.data for y in t.y)


# ------------------------------------- paleta das perguntas 3 e 5 (fix T-41)

TREZE_GRUPOS = [
    23237, 23381, 23473, 23651, 23821, 24073, 24269,
    24325, 24380, 24448, 24541, 24587, 24688,
]


def _linhas_p3(grupos, dias=(7, 8, 9)):
    linhas = []
    for grupo in grupos:
        for dia in dias:
            linhas.append(
                {
                    "group_id": grupo,
                    "sigla": f"C{grupo}" if grupo != 24587 else "POR",
                    "e_aluno": grupo == 24587,
                    "data": DIAS[dia],
                    "valor": 100.0,
                    "indice": 100.0 + dia,
                    "ptax_cotacao": 5.0,
                    "indice_ptax_base_100": 100.0,
                    "cartas_coorte": 10,
                }
            )
    return linhas


def _linhas_p5(grupos):
    return [
        {
            "group_id": grupo,
            "sigla": f"C{grupo}" if grupo != 24587 else "POR",
            "e_aluno": grupo == 24587,
            "nome": f"Carta {grupo}",
            "image_url": "https://exemplo.invalid/i.jpg",
            "url": "https://exemplo.invalid/p",
            "volatilidade": 3.0 + i,
            "retorno": 1.0 + i,
        }
        for i, grupo in enumerate(grupos)
    ]


def test_paleta_perguntas_3_e_5_nao_repete_cor_entre_13_colecoes():
    from tcg_pipeline.turma_dashboard_data import HIGHLIGHT_COLOR, collection_colors

    cores = collection_colors(TREZE_GRUPOS)

    assert set(cores) == set(TREZE_GRUPOS)
    assert len(set(cores.values())) == 13  # nenhuma cor repetida
    assert cores[24587] == HIGHLIGHT_COLOR  # a POR é a única com a cor de destaque
    assert list(cores.values()).count(HIGHLIGHT_COLOR) == 1
    assert collection_colors(reversed(TREZE_GRUPOS)) == cores  # ordem fixa por coleção
    assert len(set(collection_colors(range(1, 21)).values())) == 20
    assert len(set(collection_colors(range(1, 41)).values())) == 40  # além da paleta


def test_figuras_3_e_5_usam_cor_distinta_e_a_mesma_cor_por_colecao():
    from tcg_pipeline.turma_dashboard_data import collection_colors

    fig3 = build_question_3_figure(_linhas_p3(TREZE_GRUPOS))
    fig5 = build_question_5_figure(_linhas_p5(TREZE_GRUPOS))

    linhas = {t.name: t.line.color for t in fig3.data if t.name != "PTAX (base 100)"}
    pontos = {t.name: t.marker.color for t in fig5.data}
    assert len(linhas) == len(pontos) == 13
    assert len(set(linhas.values())) == 13 and len(set(pontos.values())) == 13
    assert linhas == pontos  # a mesma coleção tem a mesma cor nas duas perguntas
    ptax = next(t for t in fig3.data if t.name == "PTAX (base 100)")
    assert ptax.line.color not in linhas.values()
    por = next(t for t in fig3.data if t.name == "POR")
    assert por.line.width > min(t.line.width for t in fig3.data if t.name.startswith("C"))
    assert por.line.color == collection_colors(TREZE_GRUPOS)[24587]


def test_cor_da_colecao_nao_muda_quando_so_parte_aparece_na_pergunta():
    from tcg_pipeline.turma_dashboard_data import collection_colors

    todas = collection_colors(TREZE_GRUPOS)
    fig3 = build_question_3_figure(_linhas_p3(TREZE_GRUPOS), colors=todas)
    fig5 = build_question_5_figure(_linhas_p5(TREZE_GRUPOS[3:8]), colors=todas)

    linhas = {t.name: t.line.color for t in fig3.data}
    for traco in fig5.data:
        assert traco.marker.color == linhas[traco.name]
