"""RNF-07: a fase da turma não altera a coleção POR nem o gold.duckdb."""

import hashlib
from pathlib import Path

import duckdb
import pytest

from tcg_pipeline import cli
from tcg_pipeline.queries import query_pergunta_1, query_pergunta_2, query_pergunta_4
from tests.gold.test_dashboard import _dashboard_database
from tests.turma.conftest import BUCKET, FakeTurmaS3
from tests.turma.test_rebuild_turma import GOLD_KEYS, SILVER_KEYS, _bucket

TABELAS_GOLD = ("dim_produto", "fato_preco_diario", "dim_data")


def _gravar_gold(caminho: Path) -> None:
    origem = _dashboard_database()
    origem.execute(f"ATTACH '{caminho.as_posix()}' AS alvo")
    for tabela in TABELAS_GOLD:
        origem.execute(f"CREATE TABLE alvo.{tabela} AS SELECT * FROM {tabela}")
    origem.execute("DETACH alvo")
    origem.close()


def _sha(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _perguntas_da_por(caminho: Path):
    con = duckdb.connect(str(caminho), read_only=True)
    try:
        return {
            "pergunta_1": query_pergunta_1(con).fetchall(),
            "pergunta_2": query_pergunta_2(con).fetchall(),
            "pergunta_4": query_pergunta_4(con).fetchall(),
            "tabelas": sorted(r[0] for r in con.execute("SHOW TABLES").fetchall()),
        }
    finally:
        con.close()


@pytest.fixture
def rebuild_com_gold(monkeypatch, tmp_path):
    gold = tmp_path / "gold.duckdb"
    _gravar_gold(gold)
    s3 = FakeTurmaS3(_bucket())
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_dotenv", lambda **kw: None)
    monkeypatch.setattr(cli, "_create_s3_client", lambda: (s3, BUCKET))
    monkeypatch.setattr(cli, "build_silver", lambda c, *, bucket, responsavel: SILVER_KEYS)
    monkeypatch.setattr(cli, "build_gold", lambda c, *, bucket: {})
    # a gold própria é a do arquivo já criado: este teste isola a fase da turma
    monkeypatch.setattr(cli, "persist_gold", lambda c, t, *, bucket: GOLD_KEYS)
    return gold, tmp_path


def test_regressao_gold_duckdb_nao_muda_com_a_fase_da_turma(rebuild_com_gold, capsys):
    gold, tmp_path = rebuild_com_gold
    antes = _sha(gold)

    assert cli.main(["rebuild", "--responsavel", "Turma"]) == 0

    assert "Turma gravada:" in capsys.readouterr().out
    assert (tmp_path / "turma.duckdb").exists()  # a fase da turma de fato rodou
    assert _sha(gold) == antes
    assert sorted(p.name for p in tmp_path.glob("*.duckdb*")) == [
        "gold.duckdb",
        "turma.duckdb",
    ]
    con = duckdb.connect(str(gold), read_only=True)
    try:
        assert sorted(r[0] for r in con.execute("SHOW TABLES").fetchall()) == sorted(
            TABELAS_GOLD
        )
    finally:
        con.close()


def test_regressao_perguntas_1_2_e_4_da_por_inalteradas(rebuild_com_gold):
    gold, _ = rebuild_com_gold
    antes = _perguntas_da_por(gold)
    assert antes["pergunta_1"] and antes["pergunta_2"] and antes["pergunta_4"]

    assert cli.main(["rebuild", "--responsavel", "Turma"]) == 0

    assert _perguntas_da_por(gold) == antes
