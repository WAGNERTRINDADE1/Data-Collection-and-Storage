from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from src.tcg_pipeline.models import (
    CambioDiario,
    CdiDiario,
    Colecao,
    PrecoDiario,
    Produto,
)


VALID_RECORDS = [
    (
        Colecao,
        {
            "group_id": 24587,
            "nome": "Perfect Order",
            "sigla": "POR",
            "data_lancamento": date(2026, 3, 27),
            "responsavel": "Turma",
        },
    ),
    (
        Produto,
        {
            "product_id": 101,
            "group_id": 24587,
            "nome": "Example card",
            "tipo_produto": "carta",
            "raridade": "Double Rare",
            "numero": "001/159",
            "image_url": "https://example.invalid/image",
            "url": "https://example.invalid/product",
        },
    ),
    (
        PrecoDiario,
        {
            "data": date(2026, 3, 27),
            "product_id": 101,
            "group_id": 24587,
            "acabamento": "Normal",
            "market_price": 1.25,
            "low_price": 1.0,
            "mid_price": 1.2,
            "high_price": 1.5,
            "moeda": "USD",
            "fonte": "TCGPlayer",
            "chave_raw": "raw/tcgplayer/group_id=24587/data=2026-03-27/prices.json",
        },
    ),
    (
        CambioDiario,
        {
            "data": date(2026, 3, 27),
            "cotacao_compra": 5.7,
            "cotacao_venda": 5.8,
            "data_hora_cotacao": datetime(
                2026, 3, 27, 13, 0, tzinfo=timezone.utc
            ),
            "boletim": "Fechamento",
            "chave_raw": "raw/bcb_ptax/group_id=24587/data=2026-03-27/cotacao.json",
        },
    ),
    (
        CdiDiario,
        {
            "data": date(2026, 3, 27),
            "taxa_dia": 0.05,
            "chave_raw": "raw/bcb_cdi/group_id=24587/data=2026-03-27/cdi.json",
        },
    ),
]


@pytest.mark.parametrize(("model", "record"), VALID_RECORDS)
def test_models_accept_records_matching_the_silver_contract(model, record):
    validated = model.model_validate(record)

    for field, value in record.items():
        assert getattr(validated, field) == value


@pytest.mark.parametrize(
    ("model", "record", "field", "invalid_value"),
    [
        (Colecao, VALID_RECORDS[0][1], "group_id", "24587"),
        (Produto, VALID_RECORDS[1][1], "product_id", "101"),
        (PrecoDiario, VALID_RECORDS[2][1], "market_price", "1.25"),
        (CambioDiario, VALID_RECORDS[3][1], "cotacao_compra", "5.7"),
        (CdiDiario, VALID_RECORDS[4][1], "taxa_dia", "0.05"),
    ],
)
def test_models_reject_values_with_incompatible_types(
    model, record, field, invalid_value
):
    invalid_record = {**record, field: invalid_value}

    with pytest.raises(ValidationError):
        model.model_validate(invalid_record)


@pytest.mark.parametrize(
    ("model", "record", "required_field"),
    [
        (Colecao, VALID_RECORDS[0][1], "responsavel"),
        (Produto, VALID_RECORDS[1][1], "nome"),
        (PrecoDiario, VALID_RECORDS[2][1], "fonte"),
        (CambioDiario, VALID_RECORDS[3][1], "boletim"),
        (CdiDiario, VALID_RECORDS[4][1], "taxa_dia"),
    ],
)
def test_models_reject_missing_required_contract_fields(
    model, record, required_field
):
    invalid_record = dict(record)
    invalid_record.pop(required_field)

    with pytest.raises(ValidationError):
        model.model_validate(invalid_record)


def test_missing_or_null_prices_are_none_not_zero():
    record = dict(VALID_RECORDS[2][1])
    record.pop("market_price")
    record["low_price"] = None

    validated = PrecoDiario.model_validate(record)

    assert validated.market_price is None
    assert validated.low_price is None
    assert validated.mid_price == 1.2
    assert validated.high_price == 1.5


def test_integer_price_is_accepted_and_stored_as_float():
    record = {**VALID_RECORDS[2][1], "market_price": 5}

    validated = PrecoDiario.model_validate(record)

    assert validated.market_price == 5.0
    assert isinstance(validated.market_price, float)


def test_explicit_null_price_remains_none():
    record = {**VALID_RECORDS[2][1], "market_price": None}

    validated = PrecoDiario.model_validate(record)

    assert validated.market_price is None


def test_sealed_product_without_rarity_and_number_is_valid():
    record = {**VALID_RECORDS[1][1], "tipo_produto": "selado"}
    record.pop("raridade")
    record.pop("numero")

    validated = Produto.model_validate(record)

    assert validated.raridade is None
    assert validated.numero is None


def test_product_rarity_and_number_accept_explicit_null():
    record = {
        **VALID_RECORDS[1][1],
        "tipo_produto": "selado",
        "raridade": None,
        "numero": None,
    }

    validated = Produto.model_validate(record)

    assert validated.raridade is None
    assert validated.numero is None


@pytest.mark.parametrize("tipo_produto", ["booster", "Carta", ""])
def test_product_type_accepts_only_carta_or_selado(tipo_produto):
    record = {**VALID_RECORDS[1][1], "tipo_produto": tipo_produto}

    with pytest.raises(ValidationError):
        Produto.model_validate(record)


@pytest.mark.parametrize("boletim", ["Abertura", "Intermediario", ""])
def test_exchange_model_accepts_only_closing_bulletin(boletim):
    record = {**VALID_RECORDS[3][1], "boletim": boletim}

    with pytest.raises(ValidationError):
        CambioDiario.model_validate(record)


def test_model_preserves_additional_columns_without_changing_contract_fields():
    record = {**VALID_RECORDS[0][1], "origem": "config"}

    validated = Colecao.model_validate(record)

    assert validated.group_id == 24587
    assert validated.model_dump()["origem"] == "config"
