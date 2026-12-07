from datetime import date
from typing import Mapping, Protocol

import requests


BCB_PTAX_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
    "CotacaoMoedaDia(moeda=@moeda,dataCotacao=@dataCotacao)"
)
BCB_SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"


class BCBResponse(Protocol):
    status_code: int
    content: bytes


class RequestsSession(Protocol):
    def get(
        self,
        url: str,
        *,
        params: Mapping[str, str],
        timeout: float,
    ) -> BCBResponse: ...


class BancoCentralHTTPError(RuntimeError):
    """HTTP error that exposes only the response status."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(
            f"Banco Central request failed with HTTP status {status_code}"
        )


class BancoCentralClient:
    def __init__(
        self,
        *,
        timeout: float,
        session: RequestsSession | None = None,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")

        self._timeout = timeout
        self._session = session if session is not None else requests.Session()

    def fetch_ptax(self, cotacao_date: date) -> bytes:
        params = {
            "@moeda": "'USD'",
            "@dataCotacao": f"'{cotacao_date:%m-%d-%Y}'",
            "$format": "json",
        }
        return self._get(BCB_PTAX_URL, params=params)

    def fetch_cdi(self, start_date: date, end_date: date) -> bytes:
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        params = {
            "formato": "json",
            "dataInicial": start_date.strftime("%d/%m/%Y"),
            "dataFinal": end_date.strftime("%d/%m/%Y"),
        }
        return self._get(BCB_SGS_URL, params=params)

    def _get(self, url: str, *, params: Mapping[str, str]) -> bytes:
        response = self._session.get(
            url,
            params=params,
            timeout=self._timeout,
        )
        if not 200 <= response.status_code < 300:
            raise BancoCentralHTTPError(response.status_code)
        return response.content
