import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.turma.test_dashboard_data_turma import turma_duckdb_sintetico

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "dashboard" / "pages" / "turma.py"


@pytest.fixture
def pagina(monkeypatch, tmp_path):
    caminho = turma_duckdb_sintetico(tmp_path / "turma.duckdb")
    monkeypatch.setenv("TURMA_DB_PATH", str(caminho))
    for nome in ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY", "S3_REGION", "S3_BUCKET"):
        monkeypatch.delenv(nome, raising=False)

    def abrir():
        return AppTest.from_file(str(PAGINA), default_timeout=60).run()

    return abrir


def _graficos(app):
    return [json.loads(el.proto.spec) for el in app.get("plotly_chart")]


def test_dashboard_turma_mostra_tres_secoes_com_por_destacada(pagina):
    app = pagina()

    assert not app.exception, [e.value for e in app.exception]
    titulos = [h.value for h in app.header]
    assert any(t.startswith("3 ·") for t in titulos)
    assert any(t.startswith("4 ·") for t in titulos)
    assert any(t.startswith("5 ·") for t in titulos)
    q3, q4, q5 = _graficos(app)
    por = next(t for t in q3["data"] if t["name"] == "POR")
    outra = next(t for t in q3["data"] if t["name"] == "AAA")
    assert por["line"]["width"] > outra["line"]["width"]
    assert any(t["name"].startswith("PTAX") for t in q3["data"])
    assert any("<b>POR</b>" in y for t in q4["data"] for y in t["y"])
    assert {t["name"] for t in q5["data"]} == {"POR", "AAA", "BBB"}


def test_dashboard_turma_ponto_da_pergunta_5_tem_imagem_e_link(pagina):
    app = pagina()

    assert not app.exception
    _, _, q5 = _graficos(app)
    pontos = [p for t in q5["data"] for p in t["customdata"]]
    assert len(pontos) == 29
    assert all(img.startswith("https://") and url.startswith("https://") for _, img, url in pontos)
    tabela = app.dataframe[0].value  # lista com imagem e link de cada ponto
    assert len(tabela) == 29
    assert tabela["Imagem"].str.startswith("https://").all()
    assert tabela["Página"].str.startswith("https://").all()


def test_dashboard_turma_opcao_usd_troca_a_moeda_sem_erro(pagina):
    app = pagina()
    assert app.radio[0].value == "BRL"

    app.radio[0].set_value("USD").run()

    assert not app.exception
    q3, _, q5 = _graficos(app)
    assert "USD" in q3["layout"]["yaxis"]["title"]["text"]
    assert "USD" in q5["layout"]["xaxis"]["title"]["text"]


def test_dashboard_sem_s3_roda_sem_variaveis_s3(pagina):
    fontes = [
        PAGINA,
        RAIZ / "dashboard" / "estilo.py",
        RAIZ / "src" / "tcg_pipeline" / "turma_dashboard_data.py",
    ]
    for fonte in fontes:
        texto = fonte.read_text(encoding="utf-8")
        assert "boto3" not in texto and "S3_" not in texto and "put_object" not in texto

    app = pagina()  # roda com todas as S3_* removidas do ambiente

    assert not app.exception


def test_dashboard_turma_sem_banco_mostra_orientacao(monkeypatch, tmp_path):
    monkeypatch.setenv("TURMA_DB_PATH", str(tmp_path / "nao_existe.duckdb"))

    app = AppTest.from_file(str(PAGINA), default_timeout=60).run()

    assert not app.exception
    avisos = " ".join(w.value for w in app.warning)
    assert "rebuild" in avisos
    assert not app.get("plotly_chart")


# ------------------------------------------------------------------ avisos (T-42)


def _textos(app):
    elementos = (
        list(app.markdown) + list(app.caption) + list(app.info)
        + list(app.warning) + list(app.header) + list(app.subheader)
        + list(app.text) + list(app.title)
    )
    return "\n".join(
        str(el.value) for el in elementos if not str(el.value).startswith("<style>")
    )


def test_avisos_turma_mostra_excluida_com_motivo_e_serie_curta(pagina):
    app = pagina()

    assert not app.exception
    texto = _textos(app)
    assert "Limites do dado da turma" in texto
    assert "CCC" in texto and "excluída" in texto
    assert "menos de 2 datas na janela" in texto
    assert "BBB" in texto and "fora da pergunta 3" in texto
    assert "menos de 10 cartas no conjunto fixo de cartas" in texto
    assert "POR" in texto and "3 datas na janela" in texto
    assert "07/12/2026 a 09/12/2026" in texto
    assert "Série curta" in texto


def test_avisos_turma_mostra_silver_nao_auditada_rotulo_de_data_e_base_da_ptax(pagina):
    texto = _textos(pagina())

    assert "silver dos colegas não foi auditada" in texto
    assert "rótulo de data" in texto and "pode diferir entre coleções" in texto
    assert "data=D" in texto and "D-1" in texto
    assert "base 100 no primeiro dia da janela" in texto
    assert "começam depois" in texto and "base 100 numa data posterior" in texto


def test_avisos_turma_avisa_colunas_extras_ignoradas(pagina):
    texto = _textos(pagina())

    assert "cadastro_retroativo" in texto
    assert "ignoradas" in texto


def test_avisos_turma_pergunta_5_sem_cartas_nao_mostra_grafico_vazio(
    monkeypatch, tmp_path
):
    caminho = turma_duckdb_sintetico(tmp_path / "turma.duckdb", com_cartas_p5=False)
    monkeypatch.setenv("TURMA_DB_PATH", str(caminho))

    app = AppTest.from_file(str(PAGINA), default_timeout=60).run()

    assert not app.exception
    assert len(_graficos(app)) == 2  # só as perguntas 3 e 4: nada de gráfico vazio
    texto = _textos(app)
    assert "Nenhuma carta atende às regras da pergunta 5" in texto
    assert "Série curta na pergunta 5" in texto


def test_avisos_turma_textos_nao_trazem_endpoint_chave_nem_caminho_local(
    pagina, monkeypatch, tmp_path
):
    monkeypatch.setenv("S3_ENDPOINT", "https://endpoint.secreto:9000")
    monkeypatch.setenv("S3_ACCESS_KEY", "AKIAFAKEACCESSKEY")
    app = pagina()
    texto = _textos(app)

    for proibido in (str(tmp_path), "C:\\", "\\Users", "/Users", ".duckdb",
                     "endpoint", "AKIA", "S3_", "secreto"):
        assert proibido not in texto

    sem_banco = AppTest.from_file(str(PAGINA), default_timeout=60)
    monkeypatch.setenv("TURMA_DB_PATH", str(tmp_path / "ausente.duckdb"))
    sem_banco.run()
    aviso = _textos(sem_banco)
    assert "rebuild" in aviso
    for proibido in (str(tmp_path), "C:\\", "\\Users", "ausente"):
        assert proibido not in aviso


def _elementos(no):
    for filho in getattr(no, "children", {}).values():
        yield filho
        yield from _elementos(filho)


def test_pagina_turma_nao_exibe_o_termo_coorte(pagina):
    from google.protobuf.json_format import MessageToJson

    app = pagina()

    assert not app.exception
    # Todo texto exibido: títulos, legendas, avisos, rótulos, ajuda e os
    # gráficos (títulos de eixo, legenda, dica de hover).
    exibido = [MessageToJson(el.proto) for el in _elementos(app.main)]
    assert any("Limites do dado da turma" in t for t in exibido)
    com_termo = [t[:120] for t in exibido if "coorte" in t.lower()]
    assert not com_termo, com_termo
