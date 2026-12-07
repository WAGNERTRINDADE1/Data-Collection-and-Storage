from datetime import date

import pytest

from src.tcg_pipeline.clients.tcgcsv import (
    DAILY_REQUEST_LIMIT,
    MIN_REQUEST_INTERVAL_SECONDS,
    TCGCSVClient,
    TCGCSVHTTPError,
)


class FakeResponse:
    def __init__(self, content=b"{}", status_code=200):
        self.content = content
        self.status_code = status_code


class FakeSession:
    def __init__(self, responses=()):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, *, headers, timeout):
        self.calls.append({"url": url, "headers": headers, "timeout": timeout})
        if self.responses:
            return self.responses.pop(0)
        return FakeResponse()


def test_fetch_all_returns_original_bytes_from_all_tcgcsv_endpoints():
    response_bodies = (
        b' { "groups" : [{"groupId":24587}] }\n',
        b' [{"productId":101,"name":"Card"}] ',
        b' [{"productId":101,"marketPrice":2.5}] ',
    )
    session = FakeSession(
        FakeResponse(body) for body in response_bodies
    )
    sleeps = []
    client = TCGCSVClient(
        timeout=9,
        session=session,
        sleep=sleeps.append,
    )

    result = client.fetch_all()

    assert (result.groups, result.products, result.prices) == response_bodies
    assert b"productId" in result.products
    assert b"productId" in result.prices
    assert [call["url"] for call in session.calls] == [
        "https://tcgcsv.com/tcgplayer/3/groups",
        "https://tcgcsv.com/tcgplayer/3/24587/products",
        "https://tcgcsv.com/tcgplayer/3/24587/prices",
    ]
    assert sleeps == [MIN_REQUEST_INTERVAL_SECONDS] * 2
    assert all(
        call["headers"] == {"User-Agent": "colecao-por/1.0"}
        for call in session.calls
    )
    assert all(call["timeout"] == 9 for call in session.calls)


def test_http_error_raises_with_status_without_response_headers():
    session = FakeSession(
        [FakeResponse(content=b"ignored", status_code=503)]
    )
    client = TCGCSVClient(timeout=3, session=session, sleep=lambda _: None)

    with pytest.raises(TCGCSVHTTPError) as error:
        client.fetch_groups()

    assert error.value.status_code == 503
    assert "503" in str(error.value)
    assert "headers" not in str(error.value).lower()
    assert client.request_count_today == 1


def test_daily_request_limit_blocks_request_beyond_spec_limit():
    session = FakeSession()
    client = TCGCSVClient(timeout=1, session=session, sleep=lambda _: None)

    for _ in range(DAILY_REQUEST_LIMIT):
        client.fetch_groups()

    with pytest.raises(RuntimeError, match="daily request limit"):
        client.fetch_groups()

    assert len(session.calls) == DAILY_REQUEST_LIMIT
    assert client.request_count_today == DAILY_REQUEST_LIMIT


def test_daily_request_counter_resets_on_utc_date_change():
    current_day = [date(2026, 12, 7)]
    session = FakeSession()
    client = TCGCSVClient(
        timeout=1,
        session=session,
        sleep=lambda _: None,
        utc_today=lambda: current_day[0],
    )

    client.fetch_groups()
    current_day[0] = date(2026, 12, 8)
    client.fetch_groups()

    assert len(session.calls) == 2
    assert client.request_count_today == 1
