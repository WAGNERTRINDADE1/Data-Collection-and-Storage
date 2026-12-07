import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Callable, Protocol

import requests


CATEGORY_ID = 3
GROUP_ID = 24587
DAILY_REQUEST_LIMIT = 10_000
MIN_REQUEST_INTERVAL_SECONDS = 0.1
DEFAULT_USER_AGENT = "colecao-por/1.0"


class DailyRequestLimitError(RuntimeError):
    """Raised when the client has reached its daily TCGCSV request limit."""


class TCGCSVHTTPError(RuntimeError):
    """HTTP error that exposes the response status without headers or body."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"TCGCSV request failed with HTTP status {status_code}")


class TCGCSVResponse(Protocol):
    status_code: int
    content: bytes


class RequestsSession(Protocol):
    def get(
        self,
        url: str,
        *,
        headers: dict[str, str],
        timeout: float,
    ) -> TCGCSVResponse: ...


@dataclass(frozen=True)
class TCGCSVRawResponses:
    groups: bytes
    products: bytes
    prices: bytes


class TCGCSVClient:
    def __init__(
        self,
        *,
        timeout: float,
        session: RequestsSession | None = None,
        user_agent: str = DEFAULT_USER_AGENT,
        sleep: Callable[[float], None] = time.sleep,
        utc_today: Callable[[], date] | None = None,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if not user_agent.strip():
            raise ValueError("user_agent must not be empty")

        self._timeout = timeout
        self._session = session if session is not None else requests.Session()
        self._user_agent = user_agent
        self._sleep = sleep
        self._utc_today = (
            utc_today
            if utc_today is not None
            else lambda: datetime.now(timezone.utc).date()
        )
        self._request_date = self._utc_today()
        self._requests_today = 0
        self._has_requested = False

    @property
    def request_count_today(self) -> int:
        self._refresh_daily_count()
        return self._requests_today

    def fetch_groups(self) -> bytes:
        return self._get(
            f"https://tcgcsv.com/tcgplayer/{CATEGORY_ID}/groups"
        )

    def fetch_products(self) -> bytes:
        return self._get(
            f"https://tcgcsv.com/tcgplayer/{CATEGORY_ID}/{GROUP_ID}/products"
        )

    def fetch_prices(self) -> bytes:
        return self._get(
            f"https://tcgcsv.com/tcgplayer/{CATEGORY_ID}/{GROUP_ID}/prices"
        )

    def fetch_all(self) -> TCGCSVRawResponses:
        return TCGCSVRawResponses(
            groups=self.fetch_groups(),
            products=self.fetch_products(),
            prices=self.fetch_prices(),
        )

    def _refresh_daily_count(self) -> None:
        current_date = self._utc_today()
        if current_date != self._request_date:
            self._request_date = current_date
            self._requests_today = 0

    def _get(self, url: str) -> bytes:
        self._refresh_daily_count()
        if self._requests_today >= DAILY_REQUEST_LIMIT:
            raise DailyRequestLimitError(
                f"TCGCSV daily request limit of {DAILY_REQUEST_LIMIT} reached"
            )

        if self._has_requested:
            self._sleep(MIN_REQUEST_INTERVAL_SECONDS)

        self._requests_today += 1
        self._has_requested = True
        response = self._session.get(
            url,
            headers={"User-Agent": self._user_agent},
            timeout=self._timeout,
        )
        if not 200 <= response.status_code < 300:
            raise TCGCSVHTTPError(response.status_code)
        return response.content
