from datetime import date

import pyarrow as pa
import pytest

from tcg_pipeline.turma_reader import (
    Exclusion,
    PeerData,
    ReadOnlyS3,
    Window,
    read_peer,
)
from tests.turma.conftest import (
    BUCKET,
    PRECO_DIARIO_SCHEMA,
    collection_com_coluna_extra,
    collection_com_moeda_brl,
    collection_sem_market_price,
    collection_valida,
    make_collection,
)

WINDOW = Window(start=date(2026, 12, 7), end=date(2026, 12, 9))


def test_poda_data_nao_baixa_particoes_antes_da_janela(fake_s3_factory):
    s3 = fake_s3_factory(
        make_collection(
            7, ["2026-11-30", "2026-12-01", "2026-12-07", "2026-12-08"]
        )
    )

    result = read_peer(ReadOnlyS3(s3), BUCKET, 7, WINDOW)

    assert isinstance(result, PeerData)
    baixadas = s3.calls_of("get_object")
    assert not any("data=2026-11-30" in k or "data=2026-12-01" in k for k in baixadas)
    assert sum("silver/preco_diario/" in k for k in baixadas) == 2
    assert set(result.preco_diario.column("data").to_pylist()) == {
        date(2026, 12, 7),
        date(2026, 12, 8),
    }


def test_leitura_pares_ignora_colunas_extras(fake_s3_factory):
    s3 = fake_s3_factory(collection_com_coluna_extra(8))

    result = read_peer(ReadOnlyS3(s3), BUCKET, 8, WINDOW)

    assert isinstance(result, PeerData)
    assert result.preco_diario.schema == PRECO_DIARIO_SCHEMA
    assert "cadastro_retroativo" not in result.preco_diario.schema.names
    assert result.preco_diario.num_rows == 4


def test_schema_invalido_exclui_so_a_colecao_afetada(fake_s3_factory):
    s3 = fake_s3_factory(
        collection_sem_market_price(9),
        collection_valida(10),
    )
    ro = ReadOnlyS3(s3)

    ruim = read_peer(ro, BUCKET, 9, WINDOW)
    boa = read_peer(ro, BUCKET, 10, WINDOW)

    assert ruim == Exclusion(9, "schema fora do contrato")
    assert isinstance(boa, PeerData)


def test_schema_com_tipo_incompativel_exclui_a_colecao(fake_s3_factory):
    objects = collection_valida(11, dates=("2026-12-07", "2026-12-08"))
    import io

    import pyarrow.parquet as pq

    key = next(k for (_, k) in objects if "preco_diario" in k)
    table = pq.read_table(io.BytesIO(objects[(BUCKET, key)]))
    table = table.set_column(
        table.schema.get_field_index("market_price"),
        "market_price",
        pa.array([str(v) for v in table.column("market_price").to_pylist()]),
    )
    out = io.BytesIO()
    pq.write_table(table, out)
    objects[(BUCKET, key)] = out.getvalue()
    s3 = fake_s3_factory(objects)

    assert read_peer(ReadOnlyS3(s3), BUCKET, 11, WINDOW) == Exclusion(
        11, "schema fora do contrato"
    )


def test_moeda_nao_usd_exclui_a_colecao_inteira(fake_s3_factory):
    s3 = fake_s3_factory(collection_com_moeda_brl(12))

    result = read_peer(ReadOnlyS3(s3), BUCKET, 12, WINDOW)

    assert result == Exclusion(12, "moeda diferente de USD")


def test_erro_de_leitura_de_uma_colecao_vira_exclusao_sem_credenciais(
    fake_s3_factory,
):
    s3 = fake_s3_factory(collection_valida(13), collection_valida(14))
    original = s3.get_object

    def get_object(*, Bucket, Key):
        if "group_id=13" in Key:
            raise RuntimeError(
                "falha em https://endpoint.secreto:9000/bucket/" + Key + " AKIASECRETA"
            )
        return original(Bucket=Bucket, Key=Key)

    s3.get_object = get_object
    ro = ReadOnlyS3(s3)

    ruim = read_peer(ro, BUCKET, 13, WINDOW)
    boa = read_peer(ro, BUCKET, 14, WINDOW)

    assert isinstance(ruim, Exclusion)
    assert ruim.motivo.startswith("erro de leitura")
    assert "RuntimeError" in ruim.motivo
    for segredo in ("endpoint", "AKIA", "group_id", "silver/", "https"):
        assert segredo not in ruim.motivo
    assert isinstance(boa, PeerData)


def test_leitura_pares_so_chama_listar_e_ler(fake_s3_factory):
    s3 = fake_s3_factory(
        collection_valida(15),
        collection_com_coluna_extra(16),
        collection_sem_market_price(17),
        collection_com_moeda_brl(18),
    )
    ro = ReadOnlyS3(s3)

    for group_id in (15, 16, 17, 18):
        read_peer(ro, BUCKET, group_id, WINDOW)

    chamadas = {nome for nome, _ in s3.calls}
    assert chamadas <= {"list_objects_v2", "get_object"}
    assert s3.calls_of("put_object") == []
    assert s3.calls_of("delete_object") == []


def test_colecao_com_menos_de_2_datas_nao_baixa_produto_nem_colecao(
    fake_s3_factory,
):
    s3 = fake_s3_factory(make_collection(19, ["2026-12-07", "2026-11-01"]))

    result = read_peer(ReadOnlyS3(s3), BUCKET, 19, WINDOW)

    assert result == Exclusion(19, "menos de 2 datas na janela")
    assert s3.calls_of("get_object") == []
