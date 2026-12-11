import io
from datetime import date, datetime

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from tcg_pipeline import cli
from tcg_pipeline.gold import _SILVER_KEYS
from tcg_pipeline.silver import _CAMBIO_DIARIO_SCHEMA
from tests.turma.conftest import BUCKET, FakeTurmaS3, collection_valida, make_collection, merge

GOLD_KEYS = ["gold/group_id=24587/dim_produto.parquet"]
SILVER_KEYS = ["silver/colecao/group_id=24587/colecao.parquet"]
TURMA_KEYS = [
    f"gold/group_id=24587/turma/{n}.parquet"
    for n in ("fato_preco_turma", "dim_produto_turma", "dim_colecao_turma")
]


def _cambio_objects():
    rows = [
        {
            "data": date(2026, 12, d),
            "cotacao_compra": 5.0,
            "cotacao_venda": 5.0 + d / 100,
            "data_hora_cotacao": datetime(2026, 12, d, 13, 0),
            "boletim": "Fechamento PTAX",
            "chave_raw": f"raw/bcb_ptax/group_id=24587/data=2026-12-{d:02d}/cotacao.json",
        }
        for d in (7, 8, 9)
    ]
    out = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=_CAMBIO_DIARIO_SCHEMA), out)
    return {(BUCKET, _SILVER_KEYS["cambio_diario"]): out.getvalue()}


def _bucket():
    return merge(
        collection_valida(24587, sigla="POR", nome="Perfect Order"),
        collection_valida(100, dates=("2026-12-08", "2026-12-09"), sigla="AAA"),
        make_collection(200, ["2026-12-09"], sigla="ZZZ"),  # 1 data: excluída
        _cambio_objects(),
    )


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    s3 = FakeTurmaS3(_bucket())
    events = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_dotenv", lambda **kw: None)
    monkeypatch.setattr(cli, "_create_s3_client", lambda: (s3, BUCKET))

    def fake_silver(client, *, bucket, responsavel):
        events.append("silver")
        return SILVER_KEYS

    def fake_gold(client, *, bucket):
        events.append("gold")
        return {}

    def fake_persist_gold(client, tables, *, bucket):
        events.append("persist_gold")
        return GOLD_KEYS

    monkeypatch.setattr(cli, "build_silver", fake_silver)
    monkeypatch.setattr(cli, "build_gold", fake_gold)
    monkeypatch.setattr(cli, "persist_gold", fake_persist_gold)
    return s3, events, tmp_path


def test_rebuild_executa_fase_da_turma_depois_de_silver_e_gold(ambiente):
    s3, events, tmp_path = ambiente
    original = s3.put_object

    def put_object(**kwargs):
        events.append("turma_put")
        return original(**kwargs)

    s3.put_object = put_object

    assert cli.main(["rebuild", "--responsavel", "Turma"]) == 0

    assert events[:3] == ["silver", "gold", "persist_gold"]
    assert events[3:] == ["turma_put"] * 3
    assert sorted(s3.calls_of("put_object")) == sorted(TURMA_KEYS)
    assert (tmp_path / "turma.duckdb").exists()


def test_somente_propria_nao_lista_nem_le_pares(ambiente):
    s3, events, _ = ambiente

    assert cli.main(["rebuild", "--responsavel", "Turma", "--somente-propria"]) == 0

    assert events == ["silver", "gold", "persist_gold"]
    assert s3.calls == []


def test_somente_propria_nao_cria_turma_duckdb(ambiente, capsys):
    _, _, tmp_path = ambiente

    cli.main(["rebuild", "--responsavel", "Turma", "--somente-propria"])

    assert not (tmp_path / "turma.duckdb").exists()
    assert capsys.readouterr().out.splitlines() == [
        "Silver gravadas:",
        *[f"  {k}" for k in SILVER_KEYS],
        "Gold gravadas:",
        *[f"  {k}" for k in GOLD_KEYS],
    ]


def test_rebuild_imprime_chaves_e_exclusoes_da_turma(ambiente, capsys):
    cli.main(["rebuild", "--responsavel", "Turma"])

    linhas = capsys.readouterr().out.splitlines()
    i = linhas.index("Turma gravada:")
    assert linhas[:i] == [
        "Silver gravadas:",
        *[f"  {k}" for k in SILVER_KEYS],
        "Gold gravadas:",
        *[f"  {k}" for k in GOLD_KEYS],
    ]
    assert sorted(linhas[i + 1 : i + 4]) == sorted(f"  {k}" for k in TURMA_KEYS)
    assert linhas[i + 4 :] == [
        "Coleções excluídas da turma:",
        "  200 ZZZ: menos de 2 datas na janela",
    ]


SEGREDOS = {
    "S3_ENDPOINT": "https://endpoint.secreto:9000",
    "S3_ACCESS_KEY": "AKIAFAKEACCESSKEY",
    "S3_SECRET_KEY": "segredo-super-secreto",
}


class ListagemQuebrada(FakeTurmaS3):
    def list_objects_v2(self, **kwargs):
        raise RuntimeError(
            f"falha em {SEGREDOS['S3_ENDPOINT']} com {SEGREDOS['S3_ACCESS_KEY']}"
        )


def _sem_segredos(texto):
    for valor in SEGREDOS.values():
        assert valor not in texto
    assert "endpoint" not in texto.lower()


def test_falha_total_bucket_termina_com_codigo_3_e_preserva_saidas(
    ambiente, monkeypatch, capsys, caplog
):
    import hashlib

    import duckdb

    _, events, tmp_path = ambiente
    quebrado = ListagemQuebrada(_bucket())
    monkeypatch.setattr(cli, "_create_s3_client", lambda: (quebrado, BUCKET))
    anterior = tmp_path / "turma.duckdb"
    con = duckdb.connect(str(anterior))
    con.execute("CREATE TABLE marca AS SELECT 42 AS valor")
    con.close()
    antes = hashlib.sha256(anterior.read_bytes()).hexdigest()

    with caplog.at_level("INFO"):
        codigo = cli.main(["rebuild", "--responsavel", "Turma"])

    assert codigo == 3
    assert events == ["silver", "gold", "persist_gold"]  # próprias já gravadas
    assert hashlib.sha256(anterior.read_bytes()).hexdigest() == antes
    assert quebrado.calls_of("put_object") == []
    saida = capsys.readouterr().out
    assert "Gold gravadas:" in saida and "Turma gravada:" not in saida
    assert "falha ao listar o bucket (RuntimeError)" in caplog.text


def test_tempo_rebuild_turma_e_logado_com_particoes_lidas(ambiente, caplog):
    with caplog.at_level("INFO", logger="tcg_pipeline.cli"):
        assert cli.main(["rebuild", "--responsavel", "Turma"]) == 0

    mensagens = [r.getMessage() for r in caplog.records]
    linha = next(m for m in mensagens if m.startswith("Fase da turma:"))
    assert "partições lidas=5" in linha  # 3 da POR + 2 da coleção AAA
    assert "coleções=3" in linha
    assert " s" in linha


def test_sem_credenciais_no_log_nem_nas_mensagens(
    ambiente, monkeypatch, capsys, caplog
):
    for nome, valor in SEGREDOS.items():
        monkeypatch.setenv(nome, valor)
    quebrado = ListagemQuebrada(_bucket())

    with caplog.at_level("DEBUG"):
        monkeypatch.setattr(cli, "_create_s3_client", lambda: (quebrado, BUCKET))
        cli.main(["rebuild", "--responsavel", "Turma"])
        falha = capsys.readouterr()
        texto_falha = caplog.text + falha.out + falha.err
        _sem_segredos(texto_falha)
        assert "Traceback" not in texto_falha

        caplog.clear()
        ok = FakeTurmaS3(_bucket())
        monkeypatch.setattr(cli, "_create_s3_client", lambda: (ok, BUCKET))
        cli.main(["rebuild", "--responsavel", "Turma"])
        saida = capsys.readouterr()
        _sem_segredos(caplog.text + saida.out + saida.err)
