from datetime import date

import pytest

from tcg_pipeline.turma_nomes import TURMA_SIGLAS, resolve_nome
from tcg_pipeline.turma_reader import ReadOnlyS3, list_universe, read_colecao
from tests.turma.conftest import BUCKET, collection_valida, make_collection


def test_universo_lista_so_colecoes_com_silver_de_preco(fake_s3_factory):
    s3 = fake_s3_factory(
        collection_valida(1),
        collection_valida(2, dates=("2026-12-08", "2026-12-09")),
        collection_valida(24587),
        # Z: só silver/produto, sem preco_diario
        {
            (BUCKET, "silver/produto/group_id=99/produto.parquet"): b"x",
            (BUCKET, "raw/tcgcsv/group_id=98/data=2026-12-07/precos.json"): b"{}",
        },
        page_size=3,
    )

    universe = list_universe(ReadOnlyS3(s3), BUCKET)

    assert set(universe) == {1, 2, 24587}
    assert universe[2] == [date(2026, 12, 8), date(2026, 12, 9)]
    assert universe[24587] == [
        date(2026, 12, 7),
        date(2026, 12, 8),
        date(2026, 12, 9),
    ]


def test_universo_nao_baixa_arquivos(fake_s3_factory):
    s3 = fake_s3_factory(collection_valida(1), collection_valida(24587))

    list_universe(ReadOnlyS3(s3), BUCKET)

    assert s3.calls_of("get_object") == []
    assert s3.calls_of("put_object") == []
    assert set(s3.calls_of("list_objects_v2")) == {"silver/preco_diario/"}


def test_nomes_turma_usa_tabela_fixa_e_silver_colecao(fake_s3_factory):
    assert TURMA_SIGLAS[24587] == "POR"
    assert TURMA_SIGLAS[23381] == "TEF"

    # no grupo da tabela fixa: sigla fixa, nome da silver/colecao
    s3 = fake_s3_factory(
        make_collection(23381, ["2026-12-07"], sigla="XXX", nome="Nome da silver")
    )
    colecao = read_colecao(ReadOnlyS3(s3), BUCKET, 23381)
    assert resolve_nome(23381, colecao) == {
        "group_id": 23381,
        "sigla": "TEF",
        "nome": "Nome da silver",
    }

    # fora da tabela (23237): sigla e nome da silver/colecao
    s3 = fake_s3_factory(
        make_collection(23237, ["2026-12-07"], sigla="MEW", nome="SV: 151")
    )
    colecao = read_colecao(ReadOnlyS3(s3), BUCKET, 23237)
    assert resolve_nome(23237, colecao) == {
        "group_id": 23237,
        "sigla": "MEW",
        "nome": "SV: 151",
    }

    # sem silver/colecao: só o id
    s3 = fake_s3_factory(
        make_collection(555, ["2026-12-07"], with_colecao=False)
    )
    colecao = read_colecao(ReadOnlyS3(s3), BUCKET, 555)
    assert colecao is None
    assert resolve_nome(555, None) == {
        "group_id": 555,
        "sigla": "555",
        "nome": "555",
    }
    # tabela fixa sem silver/colecao: sigla fixa, nome = id
    assert resolve_nome(24587, None)["sigla"] == "POR"


def test_read_only_s3_nao_expoe_escrita(fake_s3_factory):
    s3 = ReadOnlyS3(fake_s3_factory(collection_valida(1)))

    assert hasattr(s3, "list_objects_v2")
    assert hasattr(s3, "get_object")
    for name in ("put_object", "delete_object", "delete_objects", "copy_object"):
        assert not hasattr(s3, name)
    with pytest.raises(AttributeError):
        s3.put_object(Bucket=BUCKET, Key="x", Body=b"x")
