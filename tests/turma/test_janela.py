from datetime import date

import pytest

from tcg_pipeline.turma_reader import (
    Exclusion,
    TurmaReadError,
    Window,
    compute_window,
    select_collections,
)

D = date.fromisoformat


def _universe():
    return {
        24587: [D("2026-12-07"), D("2026-12-08"), D("2026-12-09")],
        1: [D("2026-12-01"), D("2026-12-08"), D("2026-12-09"), D("2026-12-10")],
        2: [D("2026-12-09"), D("2026-12-10")],
        3: [D("2026-12-10")],
        4: [D("2026-12-01"), D("2026-12-06")],
    }


def test_janela_comeca_na_primeira_data_propria_e_termina_na_maior_do_universo():
    window = compute_window(_universe())

    assert window == Window(start=D("2026-12-07"), end=D("2026-12-10"))


def test_janela_colecao_com_menos_de_2_datas_e_excluida_com_motivo():
    window = compute_window(_universe())

    included, exclusions = select_collections(_universe(), window)

    assert set(included) == {24587, 1, 2}
    assert exclusions == [
        Exclusion(3, "menos de 2 datas na janela"),
        Exclusion(4, "menos de 2 datas na janela"),
    ]


def test_janela_primeiro_e_ultimo_dia_por_colecao():
    window = compute_window(_universe())

    included, _ = select_collections(_universe(), window)

    # a data 2026-12-01 da coleção 1 fica fora da janela
    assert included[1].dates == (D("2026-12-08"), D("2026-12-09"), D("2026-12-10"))
    assert included[1].first_day == D("2026-12-08")
    assert included[1].last_day == D("2026-12-10")
    assert included[24587].first_day == D("2026-12-07")
    assert included[24587].last_day == D("2026-12-09")
    for days in included.values():
        assert window.start <= days.first_day <= days.last_day <= window.end


def test_janela_sem_partições_da_propria_colecao_e_erro_registrado(caplog):
    universe = {1: [D("2026-12-08"), D("2026-12-09")]}

    with caplog.at_level("ERROR"), pytest.raises(TurmaReadError):
        compute_window(universe)

    assert any("24587" in record.getMessage() for record in caplog.records)
