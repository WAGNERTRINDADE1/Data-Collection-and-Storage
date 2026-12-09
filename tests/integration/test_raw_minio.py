import secrets

import boto3
import docker
import pytest
from botocore.config import Config
from docker.errors import DockerException
from testcontainers.community.minio import MinioContainer

from src.tcg_pipeline.raw import RawObjectConflictError, put_raw_immutable


# MinIO image used by the real-service integration test.
MINIO_IMAGE = "bitnamilegacy/minio:latest"
BUCKET = "raw-integration-test"
RAW_KEY = (
    "raw/tcgplayer/group_id=24587/"
    "data=2026-12-09/products.json"
)


@pytest.fixture
def minio_s3_client():
    try:
        docker_client = docker.from_env()
        docker_client.ping()
    except DockerException as error:
        pytest.skip(f"Docker não está disponível para o teste MinIO: {error}")
    finally:
        if "docker_client" in locals():
            docker_client.close()

    access_key = f"minio{secrets.token_hex(8)}"
    secret_key = secrets.token_urlsafe(24)
    minio_container = MinioContainer(
        MINIO_IMAGE,
        access_key=access_key,
        secret_key=secret_key,
    )
    minio_container.with_env("MINIO_ROOT_USER", access_key)
    minio_container.with_env("MINIO_ROOT_PASSWORD", secret_key)
    minio_container.with_command("server /bitnami/minio/data --address :9000")

    try:
        minio_container.start()
    except Exception as error:
        try:
            minio_container.stop()
        except Exception:
            pass
        pytest.skip(
            f"Imagem MinIO '{MINIO_IMAGE}' não pôde iniciar via Testcontainers: "
            f"{error}"
        )

    try:
        endpoint_url = (
            f"http://{minio_container.get_container_host_ip()}"
            f":{minio_container.get_exposed_port(9000)}"
        )
        client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )
        client.create_bucket(Bucket=BUCKET)
        yield client
    finally:
        minio_container.stop()


def test_raw_writer_is_immutable_against_real_minio(minio_s3_client):
    original_body = b'{"products":[{"productId":123,"name":"Card"}]}\n'

    first_write = put_raw_immutable(
        minio_s3_client,
        bucket=BUCKET,
        key=RAW_KEY,
        body=original_body,
    )
    original_metadata = minio_s3_client.head_object(Bucket=BUCKET, Key=RAW_KEY)
    original_etag = original_metadata["ETag"]

    repeated_write = put_raw_immutable(
        minio_s3_client,
        bucket=BUCKET,
        key=RAW_KEY,
        body=original_body,
    )
    repeated_metadata = minio_s3_client.head_object(Bucket=BUCKET, Key=RAW_KEY)

    with pytest.raises(RawObjectConflictError):
        put_raw_immutable(
            minio_s3_client,
            bucket=BUCKET,
            key=RAW_KEY,
            body=b'{"products":[{"productId":123,"name":"Changed"}]}\n',
        )

    original_after_conflict = minio_s3_client.get_object(
        Bucket=BUCKET,
        Key=RAW_KEY,
    )["Body"].read()

    with pytest.raises(ValueError, match="group_id=24587"):
        put_raw_immutable(
            minio_s3_client,
            bucket=BUCKET,
            key=(
                "raw/tcgplayer/group_id=24586/"
                "data=2026-12-09/products.json"
            ),
            body=b"{}",
        )

    assert first_write is True
    assert repeated_write is False
    assert repeated_metadata["ETag"] == original_etag
    assert original_after_conflict == original_body