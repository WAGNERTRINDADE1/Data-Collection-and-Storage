import argparse
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, TypeVar

import boto3
import requests
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

from .clients.bcb import (
    BancoCentralClient,
    BancoCentralHTTPError,
)
from .clients.tcgcsv import TCGCSVClient, TCGCSVHTTPError
from .gold import _SILVER_KEYS, _read_parquet, _rows, build_gold, persist_gold
from .raw import (
    PtaxCorrectionStatus,
    RawObjectConflictError,
    S3Client,
    put_raw_immutable,
    replace_empty_ptax_if_corrected,
)
from .silver import build_silver
from .turma import OwnData, OwnPrefixWriter, build_turma_tables, persist_turma
from .turma_nomes import resolve_nome
from .turma_reader import (
    Exclusion,
    ReadOnlyS3,
    TurmaReadError,
    compute_window,
    list_universe,
    read_colecao,
    read_peer,
    select_collections,
)


GROUP_ID = 24587
HTTP_TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 3
RETRY_DELAYS_SECONDS = (2, 4)
DOTENV_PATH = Path(__file__).resolve().parents[2] / ".env"
LOGGER = logging.getLogger(__name__)
_RETRYABLE_EXCEPTIONS = (
    requests.RequestException,
    TCGCSVHTTPError,
    BancoCentralHTTPError,
    BotoCoreError,
    ClientError,
)
_T = TypeVar("_T")


@dataclass
class CollectionResult:
    written: list[str] = field(default_factory=list)
    already_existing: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)


def _parse_iso_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "date must use YYYY-MM-DD format"
        ) from error
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD format")
    return parsed


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _retry(
    operation: Callable[[], _T],
    *,
    key: str,
    sleep: Callable[[float], None],
    logger: logging.Logger,
) -> _T:
    for attempt in range(MAX_ATTEMPTS):
        try:
            return operation()
        except _RETRYABLE_EXCEPTIONS:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            delay = RETRY_DELAYS_SECONDS[attempt]
            logger.warning(
                "retrying raw key %s after attempt %s/%s in %s seconds",
                key,
                attempt + 1,
                MAX_ATTEMPTS,
                delay,
            )
            sleep(delay)
    raise RuntimeError("retry loop exited unexpectedly")


def _failure_label(error: Exception) -> str:
    if isinstance(error, (TCGCSVHTTPError, BancoCentralHTTPError)):
        return f"HTTP {error.status_code}"
    if isinstance(error, ClientError):
        status = error.response.get("ResponseMetadata", {}).get(
            "HTTPStatusCode"
        )
        if isinstance(status, int):
            return f"HTTP {status}"
    return type(error).__name__


def collect(
    collection_date: date,
    *,
    tcgcsv_client: TCGCSVClient,
    banco_central_client: BancoCentralClient,
    s3_client: S3Client | None,
    bucket: str | None,
    dry_run: bool = False,
    sleep: Callable[[float], None] = time.sleep,
    emit: Callable[[str], None] | None = None,
    logger: logging.Logger = LOGGER,
) -> CollectionResult:
    if not dry_run and (s3_client is None or not bucket):
        raise ValueError("S3 client and bucket are required outside dry-run")

    date_partition = (
        f"group_id={GROUP_ID}/data={collection_date.isoformat()}"
    )
    cdi_start_date = collection_date - timedelta(days=10)
    requests_to_collect = (
        (
            f"raw/tcgplayer/{date_partition}/groups.json",
            tcgcsv_client.fetch_groups,
        ),
        (
            f"raw/tcgplayer/{date_partition}/products.json",
            tcgcsv_client.fetch_products,
        ),
        (
            f"raw/tcgplayer/{date_partition}/prices.json",
            tcgcsv_client.fetch_prices,
        ),
        (
            f"raw/bcb_ptax/{date_partition}/cotacao.json",
            lambda: banco_central_client.fetch_ptax(collection_date),
        ),
        (
            f"raw/bcb_cdi/{date_partition}/cdi.json",
            lambda: banco_central_client.fetch_cdi(
                cdi_start_date, collection_date
            ),
        ),
    )
    result = CollectionResult()
    write_output = emit if emit is not None else print

    for key, fetch in requests_to_collect:
        try:
            body = _retry(
                fetch,
                key=key,
                sleep=sleep,
                logger=logger,
            )
        except _RETRYABLE_EXCEPTIONS as error:
            result.failed[key] = _failure_label(error)
            continue

        if dry_run:
            write_output(f"{key}\t{len(body)} bytes")
            continue

        try:
            created = _retry(
                lambda: put_raw_immutable(
                    s3_client,
                    bucket=bucket,
                    key=key,
                    body=body,
                ),
                key=key,
                sleep=sleep,
                logger=logger,
            )
        except RawObjectConflictError:
            logger.warning(
                "raw key already exists with different content; preserving it: %s",
                key,
            )
            result.already_existing.append(key)
        except _RETRYABLE_EXCEPTIONS as error:
            result.failed[key] = _failure_label(error)
        else:
            if created:
                result.written.append(key)
            else:
                result.already_existing.append(key)

    return result


def _create_s3_client():
    required = (
        "S3_ENDPOINT",
        "S3_ACCESS_KEY",
        "S3_SECRET_KEY",
        "S3_REGION",
        "S3_BUCKET",
    )
    missing = [
        name
        for name in required
        if not os.environ.get(name, "").strip()
    ]
    if missing:
        raise ValueError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    client = boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT"],
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
        region_name=os.environ["S3_REGION"],
        config=Config(s3={"addressing_style": "path"}),
    )
    return client, os.environ["S3_BUCKET"]


def _print_result(result: CollectionResult) -> None:
    for heading, keys in (
        ("Gravadas", result.written),
        ("Já existiam", result.already_existing),
    ):
        print(f"{heading}:")
        if keys:
            for key in keys:
                print(f"  {key}")
        else:
            print("  nenhuma")

    print("Falharam:")
    if result.failed:
        for key, reason in result.failed.items():
            print(f"  {key} ({reason})")
    else:
        print("  nenhuma")


def _fix_ptax(cotacao_date: date) -> int:
    try:
        s3_client, bucket = _create_s3_client()
    except ValueError as error:
        LOGGER.error("%s", error)
        return 2

    bcb_client = BancoCentralClient(timeout=HTTP_TIMEOUT_SECONDS)
    body = bcb_client.fetch_ptax(cotacao_date)
    key = (
        f"raw/bcb_ptax/group_id={GROUP_ID}/"
        f"data={cotacao_date.isoformat()}/cotacao.json"
    )
    result = replace_empty_ptax_if_corrected(
        s3_client,
        bucket=bucket,
        key=key,
        body=body,
    )
    messages = {
        PtaxCorrectionStatus.CORRECTED: f"PTAX corrigida: {key}",
        PtaxCorrectionStatus.NO_CLOSING_BULLETIN: (
            f"Sem fechamento ainda; objeto preservado: {key}"
        ),
        PtaxCorrectionStatus.OBJECT_NOT_EMPTY: (
            f"Objeto não vazio; preservado: {key}"
        ),
        PtaxCorrectionStatus.OBJECT_MISSING: (
            f"Objeto ausente; nenhuma correção criada: {key}"
        ),
        PtaxCorrectionStatus.OBJECT_CHANGED: (
            f"Objeto alterado durante a correção; preservado: {key}"
        ),
    }
    print(messages[result])
    return 0


def _run_turma_phase(
    s3_client, bucket: str, duckdb_path: str | Path = "turma.duckdb"
) -> tuple[list[str], list[tuple[int, str, str]]]:
    """Lê os pares (só leitura), monta as tabelas e grava sob `turma/`."""
    started = time.perf_counter()
    reader = ReadOnlyS3(s3_client)
    universe = list_universe(reader, bucket)
    window = compute_window(universe, GROUP_ID)
    included, exclusions = select_collections(universe, window)

    peers = []
    for group_id in included:
        result = read_peer(reader, bucket, group_id, window)
        if isinstance(result, Exclusion):
            exclusions.append(result)
        else:
            peers.append(result)
    own = next((peer for peer in peers if peer.group_id == GROUP_ID), None)
    if own is None:
        raise TurmaReadError("a própria coleção não pôde ser lida na janela")

    cambio_table = _read_parquet(
        reader, bucket=bucket, key=_SILVER_KEYS["cambio_diario"]
    )
    cambio_rows = _rows(
        cambio_table,
        table_name="cambio_diario",
        columns=(
            "data",
            "cotacao_compra",
            "cotacao_venda",
            "data_hora_cotacao",
            "boletim",
            "chave_raw",
        ),
    )

    names = {}
    for peer in peers:
        linhas = peer.colecao.to_pylist()
        names[peer.group_id] = resolve_nome(
            peer.group_id, linhas[0] if linhas else None
        )
    for exclusion in exclusions:
        names[exclusion.group_id] = resolve_nome(
            exclusion.group_id, read_colecao(reader, bucket, exclusion.group_id)
        )
    datas = {
        group_id: sum(window.start <= d <= window.end for d in days)
        for group_id, days in universe.items()
    }

    tables = build_turma_tables(
        window,
        peers,
        sorted(exclusions, key=lambda e: e.group_id),
        OwnData(peer=own, cambio_diario=cambio_rows),
        names,
        datas_na_janela=datas,
        own_group_id=GROUP_ID,
    )
    keys = persist_turma(OwnPrefixWriter(s3_client, bucket), tables, duckdb_path)
    _log_turma_timing(
        started,
        sum(len(peer.chaves_silver) for peer in peers),
        len(universe),
    )
    excluded = [
        (e.group_id, names[e.group_id]["sigla"], e.motivo)
        for e in sorted(exclusions, key=lambda e: e.group_id)
    ]
    return keys, excluded


def _handle_turma_failure(error: TurmaReadError) -> int:
    """Falha total da fase da turma: as saídas próprias já foram gravadas."""
    LOGGER.error(
        "Fase da turma falhou: %s. Silver e gold próprias mantidas; "
        "turma.duckdb anterior preservado.",
        error,
    )
    return 3


def _log_turma_timing(started: float, partitions: int, collections: int) -> None:
    LOGGER.info(
        "Fase da turma: %.2f s, partições lidas=%d, coleções=%d",
        time.perf_counter() - started,
        partitions,
        collections,
    )


def _rebuild_silver(responsavel: str, somente_propria: bool = False) -> int:
    try:
        s3_client, bucket = _create_s3_client()
    except ValueError as error:
        LOGGER.error("%s", error)
        return 2

    silver_keys = build_silver(
        s3_client,
        bucket=bucket,
        responsavel=responsavel,
    )
    gold_tables = build_gold(s3_client, bucket=bucket)
    gold_keys = persist_gold(s3_client, gold_tables, bucket=bucket)

    for heading, keys in (
        ("Silver gravadas:", silver_keys),
        ("Gold gravadas:", gold_keys),
    ):
        print(heading)
        if keys:
            for key in keys:
                print(f"  {key}")
        else:
            print("  nenhuma")

    if somente_propria:
        return 0

    try:
        turma_keys, turma_exclusions = _run_turma_phase(s3_client, bucket)
    except TurmaReadError as error:
        return _handle_turma_failure(error)
    print("Turma gravada:")
    for key in turma_keys:
        print(f"  {key}")
    if turma_exclusions:
        print("Coleções excluídas da turma:")
        for group_id, sigla, motivo in turma_exclusions:
            print(f"  {group_id} {sigla}: {motivo}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tcg_pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    collect_parser = subparsers.add_parser("collect")
    collect_parser.add_argument("--date", type=_parse_iso_date)
    collect_parser.add_argument("--dry-run", action="store_true")
    fix_ptax_parser = subparsers.add_parser("fix-ptax")
    fix_ptax_parser.add_argument("--date", required=True, type=_parse_iso_date)
    rebuild_parser = subparsers.add_parser("rebuild")
    rebuild_parser.add_argument("--responsavel", required=True)
    rebuild_parser.add_argument("--somente-propria", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    load_dotenv(dotenv_path=DOTENV_PATH, override=False)

    if args.command == "fix-ptax":
        logging.basicConfig(
            level=logging.INFO,
            format="%(levelname)s: %(message)s",
        )
        return _fix_ptax(args.date)

    if args.command == "rebuild":
        logging.basicConfig(
            level=logging.INFO,
            format="%(levelname)s: %(message)s",
        )
        return _rebuild_silver(args.responsavel, args.somente_propria)

    collection_date = args.date if args.date is not None else utc_today()
    tcgcsv_client = TCGCSVClient(timeout=HTTP_TIMEOUT_SECONDS)
    banco_central_client = BancoCentralClient(timeout=HTTP_TIMEOUT_SECONDS)

    if args.dry_run:
        s3_client = None
        bucket = None
    else:
        try:
            s3_client, bucket = _create_s3_client()
        except ValueError as error:
            LOGGER.error("%s", error)
            return 2

    result = collect(
        collection_date,
        tcgcsv_client=tcgcsv_client,
        banco_central_client=banco_central_client,
        s3_client=s3_client,
        bucket=bucket,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        if result.failed:
            LOGGER.error(
                "collection failed for keys: %s",
                "; ".join(
                    f"{key} ({reason})"
                    for key, reason in result.failed.items()
                ),
            )
    else:
        _print_result(result)

    return 1 if result.failed else 0


if __name__ == "__main__":
    sys.exit(main())
