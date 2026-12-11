from datetime import date, datetime

import pyarrow as pa

from tcg_pipeline.turma import OwnData, build_turma_tables
from tcg_pipeline.turma_reader import Exclusion, ReadOnlyS3, Window, read_peer
from tests.turma.conftest import BUCKET, make_collection

D = date.fromisoformat
WINDOW = Window(start=D("2026-12-07"), end=D("2026-12-09"))


def cambio(day, venda, boletim="Fechamento PTAX"):
    return {
        "data": D(day),
        "cotacao_compra": venda - 0.01,
        "cotacao_venda": venda,
        "data_hora_cotacao": datetime.fromisoformat(f"{day}T13:00:00"),
        "boletim": boletim,
        "chave_raw": f"raw/bcb_ptax/group_id=24587/data={day}/cotacao.json",
    }


def montar(fake_s3_factory, *, extra=None, cambios=None, colecao_100=None):
    objects = [
        make_collection(24587, ["2026-12-07", "2026-12-08", "2026-12-09"], sigla="POR"),
        colecao_100 or make_collection(100, ["2026-12-08", "2026-12-09"], sigla="AAA"),
    ]
    if extra:
        objects.append(extra)
    s3 = fake_s3_factory(*objects)
    ro = ReadOnlyS3(s3)
    own = read_peer(ro, BUCKET, 24587, WINDOW)
    peer = read_peer(ro, BUCKET, 100, WINDOW)
    rows = cambios or [cambio("2026-12-07", 5.0), cambio("2026-12-08", 5.5)]
    names = {
        24587: {"group_id": 24587, "sigla": "POR", "nome": "Perfect Order"},
        100: {"group_id": 100, "sigla": "AAA", "nome": "Colecao A"},
        200: {"group_id": 200, "sigla": "ZZZ", "nome": "Colecao Z"},
    }
    return build_turma_tables(
        WINDOW,
        [own, peer],
        [Exclusion(200, "menos de 2 datas na janela")],
        OwnData(peer=own, cambio_diario=rows),
        names,
    )


def test_tabelas_turma_tem_tres_tabelas_com_tipos_e_sem_chave_duplicada(
    fake_s3_factory,
):
    tables = montar(fake_s3_factory)

    assert set(tables) == {
        "fato_preco_turma",
        "dim_produto_turma",
        "dim_colecao_turma",
    }
    fato = tables["fato_preco_turma"]
    assert fato.schema == pa.schema(
        [
            ("data", pa.date32()),
            ("group_id", pa.int64()),
            ("product_id", pa.int64()),
            ("acabamento", pa.string()),
            ("market_price_usd", pa.float64()),
            ("market_price_brl", pa.float64()),
            ("cotacao_aplicada", pa.float64()),
            ("data_ptax", pa.date32()),
            ("chave_silver", pa.string()),
        ]
    )
    chaves = list(
        zip(
            *(fato.column(c).to_pylist() for c in ("data", "group_id", "product_id", "acabamento"))
        )
    )
    assert len(chaves) == len(set(chaves)) == 10  # (3 + 2 dias) x 2 cartas
    assert all(k.startswith("silver/preco_diario/") for k in fato.column("chave_silver").to_pylist())

    produto = tables["dim_produto_turma"]
    assert produto.schema.field("group_id").type == pa.int64()
    assert produto.schema.field("product_id").type == pa.int64()
    pk = list(zip(produto.column("group_id").to_pylist(), produto.column("product_id").to_pylist()))
    assert len(pk) == len(set(pk)) == 4

    colecao = tables["dim_colecao_turma"]
    assert colecao.schema == pa.schema(
        [
            ("group_id", pa.int64()),
            ("sigla", pa.string()),
            ("nome", pa.string()),
            ("data_lancamento", pa.date32()),
            ("e_aluno", pa.bool_()),
            ("datas_na_janela", pa.int32()),
            ("situacao", pa.string()),
            ("motivo_exclusao", pa.string()),
            ("cartas_coorte_p3", pa.int32()),
            ("motivo_exclusao_p3", pa.string()),
        ]
    )
    linhas = {r["group_id"]: r for r in colecao.to_pylist()}
    assert set(linhas) == {24587, 100, 200}
    assert linhas[24587]["e_aluno"] is True and linhas[100]["e_aluno"] is False
    assert linhas[100]["situacao"] == "incluida"
    assert linhas[100]["datas_na_janela"] == 2
    assert linhas[200]["situacao"] == "excluida"
    assert linhas[200]["motivo_exclusao"] == "menos de 2 datas na janela"
    assert linhas[200]["datas_na_janela"] == 0


def test_tabelas_turma_so_tem_cartas_de_colecoes_incluidas(fake_s3_factory):
    tables = montar(fake_s3_factory)

    fato = tables["fato_preco_turma"]
    assert set(fato.column("group_id").to_pylist()) == {24587, 100}
    assert 200 not in tables["dim_produto_turma"].column("group_id").to_pylist()
    assert set(tables["dim_produto_turma"].column("tipo_produto").to_pylist()) == {"carta"}


def test_tabelas_turma_deixa_selado_fora(fake_s3_factory):
    import io

    import pyarrow.parquet as pq

    objects = make_collection(100, ["2026-12-08", "2026-12-09"], products=(1, 2, 3), sigla="AAA")
    key = (BUCKET, "silver/produto/group_id=100/produto.parquet")
    produto = pq.read_table(io.BytesIO(objects[key])).to_pylist()
    for row in produto:
        if row["product_id"] == 3:
            row["tipo_produto"] = "selado"
    out = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(produto, schema=pq.read_table(io.BytesIO(objects[key])).schema), out)
    objects[key] = out.getvalue()

    s3 = fake_s3_factory(
        make_collection(24587, ["2026-12-07", "2026-12-08", "2026-12-09"], sigla="POR"),
        objects,
    )
    ro = ReadOnlyS3(s3)
    own = read_peer(ro, BUCKET, 24587, WINDOW)
    peer = read_peer(ro, BUCKET, 100, WINDOW)
    tables = build_turma_tables(
        WINDOW,
        [own, peer],
        [],
        OwnData(peer=own, cambio_diario=[cambio("2026-12-07", 5.0)]),
        {24587: {"group_id": 24587, "sigla": "POR", "nome": "P"}, 100: {"group_id": 100, "sigla": "A", "nome": "A"}},
    )

    assert 3 not in tables["fato_preco_turma"].column("product_id").to_pylist()
    assert 3 not in tables["dim_produto_turma"].column("product_id").to_pylist()
