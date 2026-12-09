from pathlib import Path

import vcr
import yaml

from src.tcg_pipeline.clients.tcgcsv import DEFAULT_USER_AGENT, TCGCSVClient


CASSETTE_DIRECTORY = Path(__file__).parents[1] / "cassettes"
CASSETTE_NAME = "tcgcsv_por.yaml"
ENDPOINTS = (
    "https://tcgcsv.com/tcgplayer/3/groups",
    "https://tcgcsv.com/tcgplayer/3/24587/products",
    "https://tcgcsv.com/tcgplayer/3/24587/prices",
)
SENSITIVE_HEADERS = (
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-amz-security-token",
)

TCGCSV_VCR = vcr.VCR(
    cassette_library_dir=str(CASSETTE_DIRECTORY),
    record_mode="once",
    filter_headers=SENSITIVE_HEADERS,
)


def _response_body_as_bytes(body):
    value = body["string"]
    return value if isinstance(value, bytes) else value.encode("utf-8")


def test_tcgcsv_client_replays_recorded_endpoints_and_original_bodies():
    CASSETTE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    client = TCGCSVClient(timeout=30, sleep=lambda _: None)

    with TCGCSV_VCR.use_cassette(CASSETTE_NAME) as cassette:
        responses = client.fetch_all()

    cassette_path = CASSETTE_DIRECTORY / CASSETTE_NAME
    recorded_interactions = yaml.safe_load(cassette_path.read_text(encoding="utf-8"))[
        "interactions"
    ]
    recorded_urls = [
        interaction["request"]["uri"] for interaction in recorded_interactions
    ]
    assert recorded_urls == list(ENDPOINTS)
    assert len(recorded_interactions) == 3

    for interaction in recorded_interactions:
        headers = interaction["request"]["headers"]
        user_agent = next(
            value
            for name, value in headers.items()
            if name.lower() == "user-agent"
        )
        assert user_agent == [DEFAULT_USER_AGENT]
        assert all(
            name.lower() not in SENSITIVE_HEADERS
            for name in headers
        )

    recorded_bodies = {
        interaction["request"]["uri"]: _response_body_as_bytes(
            interaction["response"]["body"]
        )
        for interaction in recorded_interactions
    }
    assert responses.groups == recorded_bodies[ENDPOINTS[0]]
    assert responses.products == recorded_bodies[ENDPOINTS[1]]
    assert responses.prices == recorded_bodies[ENDPOINTS[2]]