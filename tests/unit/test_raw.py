import hashlib
import io
import logging
from datetime import date

import pytest
from botocore.exceptions import ClientError

import src.tcg_pipeline.cli as cli
from src.tcg_pipeline.raw import (
    RawObjectConflictError,
    replace_empty_ptax_if_corrected,
    put_raw_immutable,
)


class FakeS3Client:
    def __init__(self):
        self.objects = {}
        self.put_calls = []
        self.get_calls = []
        self.if_match_calls = []

    def head_object(self, *, Bucket, Key):
        body = self.objects.get((Bucket, Key))
        if body is None:
            raise ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "HeadObject",
            )
        return {"ETag": f'"{hashlib.md5(body).hexdigest()}"'}

    def get_object(self, *, Bucket, Key):
        self.get_calls.append((Bucket, Key))
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(
        self, *, Bucket, Key, Body, IfNoneMatch=None, IfMatch=None
    ):
        self.put_calls.append((Bucket, Key, Body, IfNoneMatch))
        if IfMatch is not None:
            self.if_match_calls.append((Bucket, Key, IfMatch))
            existing = self.objects.get((Bucket, Key))
            existing_etag = (
                f'"{hashlib.md5(existing).hexdigest()}"'
                if existing is not None
                else None
            )
            if existing_etag != IfMatch:
                raise ClientError(
                    {
                        "Error": {"Code": "PreconditionFailed"},
                        "ResponseMetadata": {"HTTPStatusCode": 412},
                    },
                    "PutObject",
                )
        if IfNoneMatch == "*" and (Bucket, Key) in self.objects:
            raise ClientError(
                {
                    "Error": {
                        "Code": "PreconditionFailed",
                        "Message": "Object already exists",
                    },
                    "ResponseMetadata": {"HTTPStatusCode": 412},
                },
                "PutObject",
            )
        self.objects[(Bucket, Key)] = Body
        return {"ETag": f'"{hashlib.md5(Body).hexdigest()}"'}


RAW_KEY = (
    "raw/tcgplayer/group_id=24587/data=2026-12-07/products.json"
)
PTAX_KEY = (
    "raw/bcb_ptax/group_id=24587/data=2026-12-07/cotacao.json"
)
EMPTY_PTAX_BODY = b'{"value":[]}'
PTAX_WITH_BULLETINS_BODY = (
    b'{"value":[{"tipoBoletim":"Fechamento"}]}'
)


def test_put_raw_preserves_original_response_bytes():
    client = FakeS3Client()
    body = b' { "products" : [1, 2] }\n'

    created = put_raw_immutable(
        client,
        bucket="test-bucket",
        key=RAW_KEY,
        body=body,
    )

    assert created is True
    assert client.objects[("test-bucket", RAW_KEY)] == body
    assert client.put_calls == [("test-bucket", RAW_KEY, body, "*")]


def test_put_uses_conditional_create_to_prevent_concurrent_overwrite():
    class RacingS3Client(FakeS3Client):
        def put_object(self, *, Bucket, Key, Body, IfNoneMatch):
            self.objects[(Bucket, Key)] = b"concurrent original"
            return super().put_object(
                Bucket=Bucket,
                Key=Key,
                Body=Body,
                IfNoneMatch=IfNoneMatch,
            )

    client = RacingS3Client()

    with pytest.raises(RawObjectConflictError):
        put_raw_immutable(
            client,
            bucket="test-bucket",
            key=RAW_KEY,
            body=b"new body",
        )

    assert client.objects[("test-bucket", RAW_KEY)] == b"concurrent original"


def test_repeated_identical_write_checks_hash_and_does_not_put_again():
    client = FakeS3Client()
    body = b'{"products":[]}'
    client.objects[("test-bucket", RAW_KEY)] = body

    created = put_raw_immutable(
        client,
        bucket="test-bucket",
        key=RAW_KEY,
        body=body,
    )

    assert created is False
    assert client.get_calls == [("test-bucket", RAW_KEY)]
    assert client.put_calls == []


def test_existing_different_object_is_not_overwritten_or_deleted():
    client = FakeS3Client()
    original = b'{"products":[1]}'
    client.objects[("test-bucket", RAW_KEY)] = original

    with pytest.raises(RawObjectConflictError):
        put_raw_immutable(
            client,
            bucket="test-bucket",
            key=RAW_KEY,
            body=b'{"products":[2]}',
        )

    assert client.objects[("test-bucket", RAW_KEY)] == original
    assert client.put_calls == []


@pytest.mark.parametrize(
    "key",
    [
        "raw/tcgplayer/group_id=24586/data=2026-12-07/products.json",
        "silver/tcgplayer/group_id=24587/data=2026-12-07/products.json",
        "raw/other_group=24587/data=2026-12-07/products.json",
    ],
)
def test_write_rejects_keys_outside_collection_raw_prefix(key):
    client = FakeS3Client()

    with pytest.raises(ValueError):
        put_raw_immutable(
            client,
            bucket="test-bucket",
            key=key,
            body=b"{}",
        )

    assert client.put_calls == []


def test_write_rejects_non_bytes_body():
    client = FakeS3Client()

    with pytest.raises(TypeError):
        put_raw_immutable(
            client,
            bucket="test-bucket",
            key=RAW_KEY,
            body='{"products":[]}',
        )

    assert client.put_calls == []


def test_fix_ptax_replaces_only_empty_object_and_logs_hashes(caplog):
    client = FakeS3Client()
    client.objects[("test-bucket", PTAX_KEY)] = EMPTY_PTAX_BODY
    old_hash = hashlib.sha256(EMPTY_PTAX_BODY).hexdigest()
    new_hash = hashlib.sha256(PTAX_WITH_BULLETINS_BODY).hexdigest()

    with caplog.at_level(logging.INFO, logger="src.tcg_pipeline.raw"):
        replaced = replace_empty_ptax_if_corrected(
            client,
            bucket="test-bucket",
            key=PTAX_KEY,
            body=PTAX_WITH_BULLETINS_BODY,
        )

    expected_etag = f'"{hashlib.md5(EMPTY_PTAX_BODY).hexdigest()}"'
    assert replaced is True
    assert client.objects[("test-bucket", PTAX_KEY)] == (
        PTAX_WITH_BULLETINS_BODY
    )
    assert client.if_match_calls == [
        ("test-bucket", PTAX_KEY, expected_etag)
    ]
    assert old_hash in caplog.text
    assert new_hash in caplog.text


@pytest.mark.parametrize(
    ("existing_body", "incoming_body"),
    [
        (
            b'{"value":[{"tipoBoletim":"Abertura"}]}',
            PTAX_WITH_BULLETINS_BODY,
        ),
        (EMPTY_PTAX_BODY, EMPTY_PTAX_BODY),
    ],
)
def test_fix_ptax_does_not_replace_when_either_condition_is_missing(
    existing_body, incoming_body
):
    client = FakeS3Client()
    client.objects[("test-bucket", PTAX_KEY)] = existing_body

    replaced = replace_empty_ptax_if_corrected(
        client,
        bucket="test-bucket",
        key=PTAX_KEY,
        body=incoming_body,
    )

    assert replaced is False
    assert client.objects[("test-bucket", PTAX_KEY)] == existing_body
    assert client.put_calls == []


def test_fix_ptax_does_not_create_missing_object():
    client = FakeS3Client()

    replaced = replace_empty_ptax_if_corrected(
        client,
        bucket="test-bucket",
        key=PTAX_KEY,
        body=PTAX_WITH_BULLETINS_BODY,
    )

    assert replaced is False
    assert client.put_calls == []


@pytest.mark.parametrize(
    "key",
    [
        RAW_KEY,
        "raw/bcb_cdi/group_id=24587/data=2026-12-07/cdi.json",
        "raw/bcb_ptax/group_id=24586/data=2026-12-07/cotacao.json",
        "raw/bcb_ptax/group_id=24587/data=2026-12-07/other.json",
    ],
)
def test_fix_ptax_rejects_any_key_other_than_exact_collection_path(key):
    client = FakeS3Client()

    with pytest.raises(ValueError):
        replace_empty_ptax_if_corrected(
            client,
            bucket="test-bucket",
            key=key,
            body=PTAX_WITH_BULLETINS_BODY,
        )

    assert client.put_calls == []


def test_fix_ptax_does_not_replace_an_object_changed_after_read():
    class RacingS3Client(FakeS3Client):
        def put_object(
            self, *, Bucket, Key, Body, IfNoneMatch=None, IfMatch=None
        ):
            self.objects[(Bucket, Key)] = (
                b'{"value":[{"tipoBoletim":"Fechamento"}]}'
            )
            return super().put_object(
                Bucket=Bucket,
                Key=Key,
                Body=Body,
                IfNoneMatch=IfNoneMatch,
                IfMatch=IfMatch,
            )

    client = RacingS3Client()
    client.objects[("test-bucket", PTAX_KEY)] = EMPTY_PTAX_BODY

    replaced = replace_empty_ptax_if_corrected(
        client,
        bucket="test-bucket",
        key=PTAX_KEY,
        body=PTAX_WITH_BULLETINS_BODY,
    )

    assert replaced is False
    assert client.objects[("test-bucket", PTAX_KEY)] == (
        b'{"value":[{"tipoBoletim":"Fechamento"}]}'
    )


def test_fix_ptax_cli_uses_date_and_correction_without_network(
    monkeypatch, capsys
):
    client = FakeS3Client()
    client.objects[("test-bucket", PTAX_KEY)] = EMPTY_PTAX_BODY
    fetched_dates = []

    class FakeBancoCentralClient:
        def __init__(self, *, timeout):
            assert timeout > 0

        def fetch_ptax(self, cotacao_date):
            fetched_dates.append(cotacao_date)
            return PTAX_WITH_BULLETINS_BODY

    monkeypatch.setattr(cli, "load_dotenv", lambda **_: None)
    monkeypatch.setattr(
        cli, "_create_s3_client", lambda: (client, "test-bucket")
    )
    monkeypatch.setattr(
        cli, "BancoCentralClient", FakeBancoCentralClient
    )

    exit_code = cli.main(["fix-ptax", "--date", "2026-12-07"])

    assert exit_code == 0
    assert fetched_dates == [date(2026, 12, 7)]
    assert client.objects[("test-bucket", PTAX_KEY)] == (
        PTAX_WITH_BULLETINS_BODY
    )
    assert PTAX_KEY in capsys.readouterr().out
