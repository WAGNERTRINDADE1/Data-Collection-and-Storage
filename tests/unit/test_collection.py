import io
import logging
from datetime import date

import pytest
import requests
from botocore.exceptions import ClientError

from src.tcg_pipeline.cli import collect, main
from src.tcg_pipeline.clients.bcb import BancoCentralHTTPError
from src.tcg_pipeline.clients.tcgcsv import TCGCSVHTTPError


class FakeTCGCSVClient:
    def __init__(self, failures=None):
        self.failures = failures or {}
        self.calls = []
        self.bodies = {
            "groups": b'{"groupId":24587}',
            "products": b'[{"productId":101}]',
            "prices": b'[{"productId":101,"marketPrice":2}]',
        }

    def _fetch(self, name):
        self.calls.append(name)
        failures = self.failures.get(name, [])
        if failures:
            error = failures.pop(0)
            if error is not None:
                raise error
        return self.bodies[name]

    def fetch_groups(self):
        return self._fetch("groups")

    def fetch_products(self):
        return self._fetch("products")

    def fetch_prices(self):
        return self._fetch("prices")


class FakeBancoCentralClient:
    def __init__(self):
        self.ptax_dates = []
        self.cdi_windows = []

    def fetch_ptax(self, cotacao_date):
        self.ptax_dates.append(cotacao_date)
        return b'{"value":[{"tipoBoletim":"Abertura"}]}'

    def fetch_cdi(self, start_date, end_date):
        self.cdi_windows.append((start_date, end_date))
        return b'[{"data":"29/09/2026","valor":"0.05"}]'


class FakeS3Client:
    def __init__(self, objects=None, head_errors=None):
        self.objects = dict(objects or {})
        self.head_errors = list(head_errors or [])
        self.put_calls = []

    def head_object(self, *, Bucket, Key):
        if self.head_errors:
            error = self.head_errors.pop(0)
            if error is not None:
                raise error
        if (Bucket, Key) not in self.objects:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey"}}, "HeadObject"
            )
        return {}

    def get_object(self, *, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch):
        self.put_calls.append((Bucket, Key, Body, IfNoneMatch))
        if (Bucket, Key) in self.objects:
            raise ClientError(
                {
                    "Error": {"Code": "PreconditionFailed"},
                    "ResponseMetadata": {"HTTPStatusCode": 412},
                },
                "PutObject",
            )
        self.objects[(Bucket, Key)] = Body
        return {}


def _http_error(status_code=503):
    return ClientError(
        {
            "Error": {"Code": "ServiceUnavailable"},
            "ResponseMetadata": {"HTTPStatusCode": status_code},
        },
        "HeadObject",
    )


def _keys(collection_date="2026-10-09"):
    partition = f"group_id=24587/data={collection_date}"
    return [
        f"raw/tcgplayer/{partition}/groups.json",
        f"raw/tcgplayer/{partition}/products.json",
        f"raw/tcgplayer/{partition}/prices.json",
        f"raw/bcb_ptax/{partition}/cotacao.json",
        f"raw/bcb_cdi/{partition}/cdi.json",
    ]


def test_collect_writes_all_original_bodies_and_requests_cdi_window():
    tcgcsv = FakeTCGCSVClient()
    bcb = FakeBancoCentralClient()
    s3 = FakeS3Client()

    result = collect(
        date(2026, 10, 9),
        tcgcsv_client=tcgcsv,
        banco_central_client=bcb,
        s3_client=s3,
        bucket="test-bucket",
        sleep=lambda _: None,
    )

    keys = _keys()
    assert result.written == keys
    assert result.already_existing == []
    assert result.failed == {}
    assert bcb.ptax_dates == [date(2026, 10, 9)]
    assert bcb.cdi_windows == [(date(2026, 9, 29), date(2026, 10, 9))]
    assert s3.objects[("test-bucket", keys[0])] == tcgcsv.bodies["groups"]
    assert s3.objects[("test-bucket", keys[3])] == (
        b'{"value":[{"tipoBoletim":"Abertura"}]}'
    )
    assert s3.objects[("test-bucket", keys[4])] == (
        b'[{"data":"29/09/2026","valor":"0.05"}]'
    )


def test_collection_retries_failed_sources_and_continues_after_final_failure():
    tcgcsv = FakeTCGCSVClient(
        failures={
            "groups": [requests.Timeout(), None],
            "prices": [
                TCGCSVHTTPError(503),
                TCGCSVHTTPError(503),
                TCGCSVHTTPError(503),
            ],
        }
    )
    bcb = FakeBancoCentralClient()
    s3 = FakeS3Client()
    waits = []

    result = collect(
        date(2026, 10, 9),
        tcgcsv_client=tcgcsv,
        banco_central_client=bcb,
        s3_client=s3,
        bucket="test-bucket",
        sleep=waits.append,
    )

    assert tcgcsv.calls == [
        "groups",
        "groups",
        "products",
        "prices",
        "prices",
        "prices",
    ]
    assert waits == [2, 2, 4]
    assert result.failed == {_keys()[2]: "HTTP 503"}
    assert result.written == [_keys()[0], _keys()[1], _keys()[3], _keys()[4]]
    assert bcb.ptax_dates == [date(2026, 10, 9)]
    assert bcb.cdi_windows == [(date(2026, 9, 29), date(2026, 10, 9))]


def test_s3_transient_http_error_is_retried():
    s3 = FakeS3Client(head_errors=[_http_error()])
    waits = []

    result = collect(
        date(2026, 10, 9),
        tcgcsv_client=FakeTCGCSVClient(),
        banco_central_client=FakeBancoCentralClient(),
        s3_client=s3,
        bucket="test-bucket",
        sleep=waits.append,
    )

    assert waits == [2]
    assert result.written == _keys()
    assert result.failed == {}


def test_conflicting_existing_raw_is_preserved_and_collection_continues(caplog):
    keys = _keys()
    s3 = FakeS3Client(objects={("test-bucket", keys[0]): b"original"})

    result = collect(
        date(2026, 10, 9),
        tcgcsv_client=FakeTCGCSVClient(),
        banco_central_client=FakeBancoCentralClient(),
        s3_client=s3,
        bucket="test-bucket",
        sleep=lambda _: None,
    )

    assert result.already_existing == [keys[0]]
    assert result.written == keys[1:]
    assert result.failed == {}
    assert s3.objects[("test-bucket", keys[0])] == b"original"
    assert keys[0] in caplog.text
    assert "original" not in caplog.text


def test_dry_run_prints_only_keys_and_body_sizes_without_writing(capsys):
    tcgcsv = FakeTCGCSVClient()
    bcb = FakeBancoCentralClient()
    s3 = FakeS3Client()

    result = collect(
        date(2026, 10, 9),
        tcgcsv_client=tcgcsv,
        banco_central_client=bcb,
        s3_client=s3,
        bucket="test-bucket",
        dry_run=True,
        sleep=lambda _: None,
    )

    expected_bodies = [
        tcgcsv.bodies["groups"],
        tcgcsv.bodies["products"],
        tcgcsv.bodies["prices"],
        b'{"value":[{"tipoBoletim":"Abertura"}]}',
        b'[{"data":"29/09/2026","valor":"0.05"}]',
    ]
    assert capsys.readouterr().out.splitlines() == [
        f"{key}\t{len(body)} bytes"
        for key, body in zip(_keys(), expected_bodies)
    ]
    assert result.written == []
    assert result.already_existing == []
    assert result.failed == {}
    assert s3.objects == {}
    assert s3.put_calls == []


def test_main_loads_dotenv_and_creates_path_style_s3_client(
    monkeypatch, capsys
):
    import src.tcg_pipeline.cli as cli

    dotenv_calls = []
    client_options = {}
    config_options = {}
    s3 = FakeS3Client()

    def fake_load_dotenv(*, dotenv_path, override):
        dotenv_calls.append((dotenv_path, override))

    class FakeConfig:
        def __init__(self, *, s3):
            config_options.update(s3)

    def fake_s3_client(service_name, **kwargs):
        client_options.update(kwargs)
        assert service_name == "s3"
        return s3

    monkeypatch.setattr(cli, "load_dotenv", fake_load_dotenv)
    monkeypatch.setattr(cli, "Config", FakeConfig)
    monkeypatch.setattr(cli.boto3, "client", fake_s3_client)
    monkeypatch.setattr(cli, "utc_today", lambda: date(2026, 10, 9))
    monkeypatch.setattr(
        cli,
        "TCGCSVClient",
        lambda *, timeout: FakeTCGCSVClient(),
    )
    monkeypatch.setattr(
        cli,
        "BancoCentralClient",
        lambda *, timeout: FakeBancoCentralClient(),
    )
    for name in (
        "S3_ENDPOINT",
        "S3_ACCESS_KEY",
        "S3_SECRET_KEY",
        "S3_REGION",
        "S3_BUCKET",
    ):
        monkeypatch.setenv(name, "test")

    assert main(["collect"]) == 0

    assert dotenv_calls == [(cli.DOTENV_PATH, False)]
    assert cli.DOTENV_PATH.is_absolute()
    assert config_options == {"addressing_style": "path"}
    assert client_options["config"] is not None
    assert client_options["region_name"] == "test"
    captured = capsys.readouterr()
    assert captured.out.count("raw/") == 5
    assert "test" not in captured.out
    assert captured.err == ""


def test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results(
    monkeypatch, capsys, caplog
):
    import src.tcg_pipeline.cli as cli
    from src.tcg_pipeline.quarantine import log_rejection_counts

    dotenv_calls = []
    events = []
    s3 = FakeS3Client()
    silver_keys = [
        "silver/colecao/group_id=24587/colecao.parquet",
        "silver/produto/group_id=24587/produto.parquet",
    ]
    gold_keys = [
        "gold/group_id=24587/dim_produto.parquet",
        "gold/group_id=24587/fato_preco_diario.parquet",
    ]
    gold_tables = {"dim_produto": "synthetic table"}
    build_calls = []
    persist_calls = []

    def fake_load_dotenv(*, dotenv_path, override):
        dotenv_calls.append((dotenv_path, override))
        events.append("dotenv")

    def fake_create_s3_client():
        assert events == ["dotenv"]
        events.append("s3")
        return s3, "test-bucket"

    def fake_build_silver(s3_client, *, bucket, responsavel):
        build_calls.append((s3_client, bucket, responsavel))
        events.append("silver")
        log_rejection_counts({"produto": 2})
        return silver_keys

    def fake_build_gold(s3_client, *, bucket):
        assert events == ["dotenv", "s3", "silver"]
        assert (s3_client, bucket) == (s3, "test-bucket")
        events.append("gold")
        return gold_tables

    def fake_persist_gold(s3_client, tables, *, bucket):
        assert events == ["dotenv", "s3", "silver", "gold"]
        assert (s3_client, tables, bucket) == (
            s3,
            gold_tables,
            "test-bucket",
        )
        assert s3.objects == {}
        events.append("persist_gold")
        persist_calls.append((s3_client, tables, bucket))
        return gold_keys

    monkeypatch.setattr(cli, "load_dotenv", fake_load_dotenv)
    monkeypatch.setattr(cli, "_create_s3_client", fake_create_s3_client)
    monkeypatch.setattr(cli, "build_silver", fake_build_silver)
    monkeypatch.setattr(cli, "build_gold", fake_build_gold, raising=False)
    monkeypatch.setattr(cli, "persist_gold", fake_persist_gold, raising=False)

    with caplog.at_level(
        logging.INFO, logger="src.tcg_pipeline.quarantine"
    ):
        exit_code = main(["rebuild", "--responsavel", "Turma", "--somente-propria"])

    assert exit_code == 0
    assert dotenv_calls == [(cli.DOTENV_PATH, False)]
    assert cli.DOTENV_PATH.is_absolute()
    assert events == ["dotenv", "s3", "silver", "gold", "persist_gold"]
    assert build_calls == [(s3, "test-bucket", "Turma")]
    assert persist_calls == [(s3, gold_tables, "test-bucket")]
    assert capsys.readouterr().out.splitlines() == [
        "Silver gravadas:",
        *[f"  {key}" for key in silver_keys],
        "Gold gravadas:",
        *[f"  {key}" for key in gold_keys],
    ]
    assert "table=produto count=2" in caplog.text
    assert "table=colecao count=0" in caplog.text


@pytest.mark.parametrize(
    "error",
    [TCGCSVHTTPError(502), BancoCentralHTTPError(502)],
)
def test_http_errors_do_not_expose_headers_or_credentials(error):
    assert "502" in str(error)
    assert "headers" not in str(error).lower()
