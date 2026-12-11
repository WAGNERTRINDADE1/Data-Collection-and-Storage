import hashlib
import re
from pathlib import Path

import duckdb
import pytest

from tcg_pipeline.turma import (
    OWN_PREFIX,
    OwnPrefixWriter,
    WriteOutsidePrefixError,
    persist_turma,
)
from tests.turma.conftest import BUCKET, FakeTurmaS3
from tests.turma.test_selecao_turma import (
    D1,
    D2,
    colecao_row,
    fato_row,
    produto_row,
    tabelas,
)

CHAVES = [
    f"gold/group_id=24587/turma/{nome}.parquet"
    for nome in ("fato_preco_turma", "dim_produto_turma", "dim_colecao_turma")
]


def _tables():
    fato = [
        fato_row(1, 1, "Normal", D1, 10.0),
        fato_row(1, 1, "Normal", D2, 11.0),
    ]
    return tabelas(fato, [produto_row(1, 1)], [colecao_row(1)])


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_persist_turma_grava_tres_parquets_em_gold_turma(tmp_path):
    s3 = FakeTurmaS3()

    keys = persist_turma(
        OwnPrefixWriter(s3, BUCKET), _tables(), tmp_path / "turma.duckdb"
    )

    assert sorted(keys) == sorted(CHAVES)
    assert sorted(s3.calls_of("put_object")) == sorted(CHAVES)
    assert {k for (_, k) in s3.objects} == set(CHAVES)
    assert s3.calls_of("delete_object") == []


def test_persist_turma_cria_turma_duckdb_dos_parquets(tmp_path):
    path = tmp_path / "turma.duckdb"

    persist_turma(OwnPrefixWriter(FakeTurmaS3(), BUCKET), _tables(), path)

    con = duckdb.connect(str(path), read_only=True)
    try:
        nomes = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
        assert nomes == {"fato_preco_turma", "dim_produto_turma", "dim_colecao_turma"}
        assert con.execute("SELECT COUNT(*) FROM fato_preco_turma").fetchone()[0] == 2
        tipos = dict(con.execute("DESCRIBE fato_preco_turma").fetchall()[i][:2] for i in range(9))
        assert tipos["data"] == "DATE" and tipos["group_id"] == "BIGINT"
        assert tipos["market_price_usd"] == "DOUBLE"
    finally:
        con.close()
    assert [p.name for p in tmp_path.iterdir()] == ["turma.duckdb"]


def test_persist_turma_troca_atomica_preserva_arquivo_anterior_em_falha(tmp_path):
    path = tmp_path / "turma.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE marca AS SELECT 42 AS valor")
    con.close()
    antes = _hash(path)

    class Quebra(FakeTurmaS3):
        def put_object(self, **kwargs):
            if len(self.calls_of("put_object")) == 1:
                raise RuntimeError("falha no meio")
            return super().put_object(**kwargs)

    with pytest.raises(RuntimeError, match="falha no meio"):
        persist_turma(OwnPrefixWriter(Quebra(), BUCKET), _tables(), path)

    assert _hash(path) == antes
    assert [p.name for p in tmp_path.iterdir()] == ["turma.duckdb"]


@pytest.mark.parametrize(
    "key",
    [
        "gold/group_id=23821/turma/fato_preco_turma.parquet",
        "gold/group_id=24587/fato_preco_turma.parquet",
        "gold/group_id=24587/gold_turma/x.parquet",
        "gold_turma/group_id=24587/turma/x.parquet",
        "silver/preco_diario/group_id=24587/data=2026-12-07/x.parquet",
        "silver/colecao/group_id=24587/colecao.parquet",
        "raw/tcgplayer/group_id=24587/data=2026-12-07/prices.json",
        "gold/group_id=24587/turma/../../../raw/x.json",
        "gold/group_id=24587/turma",
        "",
    ],
)
def test_writer_recusa_chave_fora_de_group_id_24587(key):
    s3 = FakeTurmaS3()
    writer = OwnPrefixWriter(s3, BUCKET)

    with pytest.raises(WriteOutsidePrefixError):
        writer.put(key, b"x")

    assert s3.calls == []
    assert s3.objects == {}


def test_writer_aceita_chave_dentro_do_prefixo():
    s3 = FakeTurmaS3()

    OwnPrefixWriter(s3, BUCKET).put(OWN_PREFIX + "x.parquet", b"x")

    assert s3.calls_of("put_object") == [OWN_PREFIX + "x.parquet"]


def test_writer_nao_oferece_remocao_nem_copia():
    s3 = FakeTurmaS3()
    writer = OwnPrefixWriter(s3, BUCKET)

    for nome in ("delete_object", "delete_objects", "copy_object", "put_object", "client"):
        assert not hasattr(writer, nome)
    with pytest.raises(AttributeError):
        writer.delete_object(Bucket=BUCKET, Key=OWN_PREFIX + "x")
    assert s3.calls == []


def test_extensao_tem_um_unico_caminho_de_escrita_no_s3():
    src = Path(__file__).parents[2] / "src" / "tcg_pipeline"
    arquivos = [src / "turma.py", src / "turma_reader.py", src / "turma_nomes.py"]
    texto = "\n".join(a.read_text(encoding="utf-8") for a in arquivos)

    assert len(re.findall(r"\.put_object\(", texto)) == 1
    for proibido in ("delete_object", "delete_objects", "copy_object", "copy("):
        assert proibido not in texto


def test_persist_turma_nao_toca_no_gold_duckdb(tmp_path):
    gold = tmp_path / "gold.duckdb"
    con = duckdb.connect(str(gold))
    con.execute("CREATE TABLE dim_data AS SELECT 1 AS x")
    con.close()
    antes = _hash(gold)

    persist_turma(
        OwnPrefixWriter(FakeTurmaS3(), BUCKET), _tables(), tmp_path / "turma.duckdb"
    )

    assert _hash(gold) == antes
    with pytest.raises(ValueError):
        persist_turma(OwnPrefixWriter(FakeTurmaS3(), BUCKET), _tables(), gold)
    assert _hash(gold) == antes
