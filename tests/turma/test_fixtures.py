import io

import pyarrow.parquet as pq

from tests.turma.conftest import (
    BUCKET,
    PRECO_DIARIO_SCHEMA,
    collection_com_coluna_extra,
    collection_com_moeda_brl,
    collection_com_poucas_datas,
    collection_sem_market_price,
    collection_valida,
)


def test_fixtures_s3_registra_chamadas_e_pagina_listagem(fake_s3_factory):
    s3 = fake_s3_factory(collection_valida(100), page_size=2)

    keys, token = [], None
    while True:
        kwargs = {"Bucket": BUCKET, "Prefix": "silver/preco_diario/"}
        if token:
            kwargs["ContinuationToken"] = token
        page = s3.list_objects_v2(**kwargs)
        keys += [item["Key"] for item in page["Contents"]]
        if not page["IsTruncated"]:
            break
        token = page["NextContinuationToken"]

    assert len(keys) == 3
    assert keys == sorted(keys)
    assert len(s3.calls_of("list_objects_v2")) == 2

    s3.get_object(Bucket=BUCKET, Key=keys[0])
    s3.put_object(Bucket=BUCKET, Key="gold/x", Body=b"x")
    s3.delete_object(Bucket=BUCKET, Key="gold/x")
    assert s3.calls_of("get_object") == [keys[0]]
    assert s3.calls_of("put_object") == ["gold/x"]
    assert s3.calls_of("delete_object") == ["gold/x"]
    assert (BUCKET, "gold/x") not in s3.objects


def _preco_table(objects, group_id):
    key = next(
        k
        for (_, k) in objects
        if k.startswith(f"silver/preco_diario/group_id={group_id}/")
    )
    return pq.read_table(io.BytesIO(objects[(BUCKET, key)]))


def test_fixtures_geram_parquet_com_contrato():
    valida = collection_valida(100)
    assert len([k for _, k in valida if "preco_diario" in k]) == 3
    table = _preco_table(valida, 100)
    assert table.schema == PRECO_DIARIO_SCHEMA
    assert len(table.schema.names) == 11

    extra = _preco_table(collection_com_coluna_extra(101), 101)
    assert "cadastro_retroativo" in extra.schema.names
    assert extra.schema.names[:11] == PRECO_DIARIO_SCHEMA.names

    sem = _preco_table(collection_sem_market_price(102), 102)
    assert "market_price" not in sem.schema.names

    brl = _preco_table(collection_com_moeda_brl(103), 103)
    assert set(brl.column("moeda").to_pylist()) == {"BRL"}

    poucas = collection_com_poucas_datas(104)
    assert len([k for _, k in poucas if "preco_diario" in k]) == 1
