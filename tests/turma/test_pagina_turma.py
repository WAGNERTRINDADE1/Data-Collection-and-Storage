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
