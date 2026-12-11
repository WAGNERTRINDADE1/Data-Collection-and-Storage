"""RNF-06: o `rebuild` sintético só grava sob group_id=24587 e nunca remove."""

import pytest

from tcg_pipeline import cli
from tcg_pipeline.turma import OWN_PREFIX
from tests.turma.conftest import BUCKET, FakeTurmaS3
from tests.turma.test_rebuild_turma import _bucket

PROPRIO = "group_id=24587"


def _chaves_de_pares(s3):
    return {k: v for (_, k), v in s3.objects.items() if PROPRIO not in k}


@pytest.fixture
def rebuild_completo(monkeypatch, tmp_path):
    """Roda o rebuild; a silver e a gold próprias gravam como as reais (sob 24587)."""
    s3 = FakeTurmaS3(_bucket())
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_dotenv", lambda **kw: None)
    monkeypatch.setattr(cli, "_create_s3_client", lambda: (s3, BUCKET))

    def gravar(chave):
        s3.put_object(Bucket=BUCKET, Key=chave, Body=b"conteudo proprio")
        return chave

    monkeypatch.setattr(
        cli, "build_silver",
        lambda client, *, bucket, responsavel: [
            gravar(f"silver/cdi_diario/{PROPRIO}/cdi_diario.parquet")
        ],
    )
    monkeypatch.setattr(cli, "build_gold", lambda client, *, bucket: {})
    monkeypatch.setattr(
        cli, "persist_gold",
        lambda client, tables, *, bucket: [
            gravar(f"gold/{PROPRIO}/dim_produto.parquet")
        ],
    )

    def executar(argumentos=("rebuild", "--responsavel", "Turma")):
        return cli.main(list(argumentos))

    return s3, executar


def test_escrita_fora_do_prefixo_rebuild_completo_so_grava_sob_group_id_24587(
    rebuild_completo,
):
    s3, executar = rebuild_completo

    assert executar() == 0

    escritas = s3.calls_of("put_object")
    assert len(escritas) == 5  # silver e gold próprias + 3 tabelas da turma
    assert all(PROPRIO in chave.split("/") for chave in escritas)
    turma = [c for c in escritas if c.startswith(OWN_PREFIX)]
    assert len(turma) == 3
    assert {c for c in escritas if c not in turma} == {
        f"silver/cdi_diario/{PROPRIO}/cdi_diario.parquet",
        f"gold/{PROPRIO}/dim_produto.parquet",
    }


def test_escrita_fora_do_prefixo_nenhuma_remocao_e_nenhuma_chave_de_par_alterada(
    rebuild_completo,
):
    s3, executar = rebuild_completo
    pares_antes = _chaves_de_pares(s3)
    assert pares_antes  # há silver e raw de pares no dublê

    assert executar() == 0
    assert executar() == 0  # segunda execução sobrescreve só o que é próprio

    assert _chaves_de_pares(s3) == pares_antes  # mesmas chaves, mesmo conteúdo
    nomes = {nome for nome, _ in s3.calls}
    assert nomes <= {"list_objects_v2", "get_object", "put_object"}
    assert s3.calls_of("delete_object") == []
    escritas = s3.calls_of("put_object")
    assert not any(PROPRIO not in c.split("/") for c in escritas)
    assert not any(
        c in pares_antes for c in escritas
    )  # nenhuma escrita tocou chave de par


def test_escrita_fora_do_prefixo_falha_total_do_bucket_nao_grava_nada_de_par(
    rebuild_completo, monkeypatch
):
    s3, _ = rebuild_completo

    class Quebrado(FakeTurmaS3):
        def list_objects_v2(self, **kwargs):
            raise RuntimeError("listagem indisponível")

    quebrado = Quebrado(dict(s3.objects))
    pares = _chaves_de_pares(quebrado)
    monkeypatch.setattr(cli, "_create_s3_client", lambda: (quebrado, BUCKET))

    assert cli.main(["rebuild", "--responsavel", "Turma"]) == 3

    assert _chaves_de_pares(quebrado) == pares
    assert not any(c.startswith(OWN_PREFIX) for c in quebrado.calls_of("put_object"))
    assert quebrado.calls_of("delete_object") == []
