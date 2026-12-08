import json
import logging

from src.tcg_pipeline.models import Produto
from src.tcg_pipeline.quarantine import (
    log_rejection_counts,
    validate_or_quarantine,
)


BUCKET = "test-bucket"
RAW_KEY = (
    "raw/tcgplayer/group_id=24587/data=2026-12-07/products.json"
)
VALID_PRODUCT = {
    "product_id": 101,
    "group_id": 24587,
    "nome": "Example product",
    "tipo_produto": "carta",
    "raridade": "Double Rare",
    "numero": "001/159",
    "image_url": "https://example.invalid/image",
    "url": "https://example.invalid/product",
}


class FakeS3Client:
    def __init__(self):
        self.objects = {}
        self.put_calls = []

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch):
        self.put_calls.append((Bucket, Key, Body, IfNoneMatch))
        if IfNoneMatch != "*":
            raise AssertionError("Quarantine writes must be conditional")
        if (Bucket, Key) in self.objects:
            raise AssertionError("Quarantine objects must not be overwritten")
        self.objects[(Bucket, Key)] = Body


def test_valid_record_returns_model_without_writing_or_incrementing_rejections():
    client = FakeS3Client()
    rejections = {}

    validated = validate_or_quarantine(
        VALID_PRODUCT,
        Produto,
        table="produto",
        raw_key=RAW_KEY,
        s3_client=client,
        bucket=BUCKET,
        rejection_counts=rejections,
    )

    assert isinstance(validated, Produto)
    assert validated.product_id == VALID_PRODUCT["product_id"]
    assert client.put_calls == []
    assert rejections == {}


def test_invalid_record_is_quarantined_with_original_data_and_safe_reason():
    client = FakeS3Client()
    rejections = {}
    invalid_record = {**VALID_PRODUCT, "product_id": "not-an-id"}

    validated = validate_or_quarantine(
        invalid_record,
        Produto,
        table="produto",
        raw_key=RAW_KEY,
        s3_client=client,
        bucket=BUCKET,
        rejection_counts=rejections,
    )

    assert validated is None
    assert rejections == {"produto": 1}
    assert len(client.put_calls) == 1
    bucket, key, body, if_none_match = client.put_calls[0]
    assert bucket == BUCKET
    assert key.startswith(
        "quarentena/produto/group_id=24587/data=2026-12-07/"
    )
    assert key.endswith(".json")
    assert if_none_match == "*"
    payload = json.loads(body)
    assert payload["record"] == invalid_record
    assert "product_id" in payload["reason"]
    assert "not-an-id" not in payload["reason"]


def test_repeated_invalid_records_get_unique_keys_without_overwriting():
    client = FakeS3Client()
    rejections = {}
    invalid_record = {**VALID_PRODUCT, "product_id": "invalid"}

    for _ in range(2):
        assert (
            validate_or_quarantine(
                invalid_record,
                Produto,
                table="produto",
                raw_key=RAW_KEY,
                s3_client=client,
                bucket=BUCKET,
                rejection_counts=rejections,
            )
            is None
        )

    keys = [call[1] for call in client.put_calls]
    assert len(keys) == 2
    assert len(set(keys)) == 2
    assert len(client.objects) == 2
    assert all(call[3] == "*" for call in client.put_calls)
    assert rejections == {"produto": 2}


def test_rejection_counts_are_logged_for_each_silver_table(caplog):
    with caplog.at_level(
        logging.INFO, logger="src.tcg_pipeline.quarantine"
    ):
        log_rejection_counts({"produto": 2, "cdi_diario": 1})

    for table, count in (
        ("colecao", 0),
        ("produto", 2),
        ("preco_diario", 0),
        ("cambio_diario", 0),
        ("cdi_diario", 1),
    ):
        assert f"table={table} count={count}" in caplog.text
