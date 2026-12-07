from datetime import date

import pytest

from src.tcg_pipeline.clients.bcb import (
    BCB_PTAX_URL,
    BCB_SGS_URL,
    BancoCentralClient,
    BancoCentralHTTPError,
)


class FakeResponse:
    def __init__(self, content=b"{}", status_code=200):
        self.content = content
        self.status_code = status_code


class FakeSession:
    def __init__(self, responses=()):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, *, params, timeout):
        self.calls.append(
            {"url": url, "params": params, "timeout": timeout}
        )
        if self.responses:
            return self.responses.pop(0)
        return FakeResponse()


def test_fetch_ptax_preserves_original_response_and_all_boletins():
    body = (
        b'{"value":[{"tipoBoletim":"Abertura"},'
        b'{"tipoBoletim":"Fechamento"}]}'
    )
    session = FakeSession([FakeResponse(content=body)])
    client = BancoCentralClient(timeout=8, session=session)

    result = client.fetch_ptax(date(2026, 10, 9))

    assert result == body
    assert isinstance(result, bytes)
    assert session.calls == [
        {
            "url": BCB_PTAX_URL,
            "params": {
                "@moeda": "'USD'",
                "@dataCotacao": "'10-09-2026'",
                "$format": "json",
            },
            "timeout": 8,
        }
    ]


def test_fetch_ptax_returns_bytes_when_day_has_no_quotes():
    body = b'{"value":[]}'
    session = FakeSession([FakeResponse(content=body)])
    client = BancoCentralClient(timeout=4, session=session)

    assert client.fetch_ptax(date(2026, 10, 10)) == body


def test_fetch_cdi_formats_window_and_preserves_original_response():
    body = b'[{"data":"09/10/2026","valor":"0.05"}]\n'
    session = FakeSession([FakeResponse(content=body)])
    client = BancoCentralClient(timeout=6, session=session)

    result = client.fetch_cdi(date(2026, 10, 1), date(2026, 10, 9))

    assert result == body
    assert session.calls == [
        {
            "url": BCB_SGS_URL,
            "params": {
                "formato": "json",
                "dataInicial": "01/10/2026",
                "dataFinal": "09/10/2026",
            },
            "timeout": 6,
        }
    ]


def test_http_error_raises_with_status_without_headers_or_body():
    session = FakeSession([FakeResponse(content=b"ignored", status_code=502)])
    client = BancoCentralClient(timeout=5, session=session)

    with pytest.raises(BancoCentralHTTPError) as error:
        client.fetch_cdi(date(2026, 10, 1), date(2026, 10, 9))

    assert error.value.status_code == 502
    assert str(error.value) == "Banco Central request failed with HTTP status 502"


def test_fetch_cdi_rejects_reversed_date_window_without_request():
    session = FakeSession()
    client = BancoCentralClient(timeout=5, session=session)

    with pytest.raises(ValueError, match="start_date must be on or before end_date"):
        client.fetch_cdi(date(2026, 10, 10), date(2026, 10, 9))

    assert session.calls == []
