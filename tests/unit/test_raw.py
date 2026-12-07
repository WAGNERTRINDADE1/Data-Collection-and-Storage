import hashlib
import io

import pytest
from botocore.exceptions import ClientError

from src.tcg_pipeline.raw import (
    RawObjectConflictError,
    put_raw_immutable,
)


class FakeS3Client:
    def __init__(self):
        self.objects = {}
        self.put_calls = []
        self.get_calls = []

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

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch):
        self.put_calls.append((Bucket, Key, Body, IfNoneMatch))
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
