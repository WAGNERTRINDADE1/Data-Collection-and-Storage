from datetime import date

import pytest

from tests.turma.test_tabelas_turma import cambio, montar

D = date.fromisoformat


def _linha(fato, group_id, product_id, day):
    return next(
        r
        for r in fato.to_pylist()
        if (r["group_id"], r["product_id"], r["data"]) == (group_id, product_id, D(day))
    )


def test_conversao_turma_usa_cotacao_da_data_e_a_anterior_em_dia_sem_ptax(
    fake_s3_factory,
):
    # PTAX só em 07 e 08/12; 09/12 usa a de 08/12
    fato = montar(fake_s3_factory)["fato_preco_turma"]

    r07 = _linha(fato, 24587, 1, "2026-12-07")
    assert r07["cotacao_aplicada"] == 5.0
    assert r07["data_ptax"] == D("2026-12-07")
    assert r07["market_price_brl"] == pytest.approx(r07["market_price_usd"] * 5.0)

    r08 = _linha(fato, 100, 1, "2026-12-08")
    assert r08["cotacao_aplicada"] == 5.5
    assert r08["market_price_brl"] == pytest.approx(r08["market_price_usd"] * 5.5)

    r09 = _linha(fato, 100, 1, "2026-12-09")
    assert r09["cotacao_aplicada"] == 5.5
    assert r09["data_ptax"] == D("2026-12-08")
    assert r09["data_ptax"] < r09["data"]


def test_conversao_turma_usa_so_fechamento_e_a_ultima_do_dia(fake_s3_factory):
    cambios = [
        cambio("2026-12-07", 9.99, boletim="Abertura"),
        cambio("2026-12-07", 5.0),
    ]

    fato = montar(fake_s3_factory, cambios=cambios)["fato_preco_turma"]

    assert _linha(fato, 24587, 1, "2026-12-07")["cotacao_aplicada"] == 5.0


def test_conversao_turma_sem_ptax_anterior_gera_brl_nulo(fake_s3_factory):
    fato = montar(
        fake_s3_factory, cambios=[cambio("2026-12-08", 5.5)]
    )["fato_preco_turma"]

    r07 = _linha(fato, 24587, 1, "2026-12-07")
    assert r07["market_price_usd"] is not None
    assert r07["market_price_brl"] is None
    assert r07["cotacao_aplicada"] is None and r07["data_ptax"] is None
    assert _linha(fato, 24587, 1, "2026-12-08")["market_price_brl"] is not None


def test_conversao_turma_preco_nulo_em_usd_gera_brl_nulo(fake_s3_factory):
    import io

    import pyarrow.parquet as pq

    import pyarrow as pa

    from tests.turma.conftest import BUCKET, make_collection

    objects = make_collection(100, ["2026-12-08", "2026-12-09"], sigla="AAA")
    key = next(k for (_, k) in objects if "data=2026-12-08" in k)
    table = pq.read_table(io.BytesIO(objects[(BUCKET, key)]))
    rows = table.to_pylist()
    rows[0]["market_price"] = None
    out = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), out)
    objects[(BUCKET, key)] = out.getvalue()
    fato = montar(fake_s3_factory, colecao_100=objects)["fato_preco_turma"]

    nulo = _linha(fato, 100, 1, "2026-12-08")
    assert nulo["market_price_usd"] is None
    assert nulo["market_price_brl"] is None
    assert nulo["market_price_brl"] != 0
