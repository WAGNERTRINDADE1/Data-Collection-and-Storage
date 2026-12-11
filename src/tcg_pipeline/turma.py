"""Tabelas da turma: fato, dimensão de produto e dimensão de coleção."""

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from tcg_pipeline.gold import _asof_price_quotes, _latest_closing_quotes
from tcg_pipeline.queries import query_coorte_p3_turma
from tcg_pipeline.turma_reader import Exclusion, PeerData, Window

MINIMO_COORTE_P3 = 10
MOTIVO_COORTE_P3 = f"menos de {MINIMO_COORTE_P3} cartas na coorte"

FATO_SCHEMA = pa.schema(
    [
        ("data", pa.date32()),
        ("group_id", pa.int64()),
        ("product_id", pa.int64()),
        ("acabamento", pa.string()),
        ("market_price_usd", pa.float64()),
        ("market_price_brl", pa.float64()),
        ("cotacao_aplicada", pa.float64()),
        ("data_ptax", pa.date32()),
        ("chave_silver", pa.string()),
    ]
)
PRODUTO_SCHEMA = pa.schema(
    [
        ("group_id", pa.int64()),
        ("product_id", pa.int64()),
        ("nome", pa.string()),
        ("tipo_produto", pa.string()),
        ("raridade", pa.string()),
        ("numero", pa.string()),
        ("image_url", pa.string()),
        ("url", pa.string()),
    ]
)
COLECAO_SCHEMA = pa.schema(
    [
        ("group_id", pa.int64()),
        ("sigla", pa.string()),
        ("nome", pa.string()),
        ("data_lancamento", pa.date32()),
        ("e_aluno", pa.bool_()),
        ("datas_na_janela", pa.int32()),
        ("situacao", pa.string()),
        ("motivo_exclusao", pa.string()),
        ("cartas_coorte_p3", pa.int32()),
        ("motivo_exclusao_p3", pa.string()),
    ]
)


TABLE_SCHEMAS = {
    "fato_preco_turma": FATO_SCHEMA,
    "dim_produto_turma": PRODUTO_SCHEMA,
    "dim_colecao_turma": COLECAO_SCHEMA,
}


@dataclass(frozen=True)
class OwnData:
    """Silver desta coleção: a leitura de preços e a `cambio_diario`."""

    peer: PeerData
    cambio_diario: list[dict]


def _fato_rows(window, peers, produtos_carta, own_data):
    rows = []
    for peer in peers:
        chaves = peer.chaves_silver
        for row in peer.preco_diario.to_pylist():
            if not window.start <= row["data"] <= window.end:
                continue
            if (peer.group_id, row["product_id"]) not in produtos_carta:
                continue
            rows.append(
                {
                    "data": row["data"],
                    "group_id": peer.group_id,
                    "product_id": row["product_id"],
                    "acabamento": row["acabamento"],
                    "market_price_usd": row["market_price"],
                    "chave_silver": chaves.get(row["data"]),
                }
            )
    rows.sort(
        key=lambda r: (r["group_id"], r["product_id"], r["acabamento"], r["data"])
    )

    keys = [(r["data"], r["group_id"], r["product_id"], r["acabamento"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Silver da turma tem preço duplicado por carta/dia/acabamento")

    # Mesma regra do ADR-007, reaproveitando o ASOF da gold desta coleção.
    quote_dates, quotes_by_date = _latest_closing_quotes(own_data.cambio_diario)
    quotes = _asof_price_quotes(rows, quote_dates, quotes_by_date)
    for row, (rate, quote_date) in zip(rows, quotes, strict=True):
        price = row["market_price_usd"]
        row["cotacao_aplicada"] = rate
        row["data_ptax"] = quote_date
        row["market_price_brl"] = (
            price * rate if price is not None and rate is not None else None
        )
    return rows


def build_turma_tables(
    window: Window,
    peers: list[PeerData],
    exclusions: list[Exclusion],
    own_data: OwnData,
    names: dict[int, dict],
    datas_na_janela: dict[int, int] | None = None,
    own_group_id: int = 24587,
) -> dict[str, pa.Table]:
    produto_rows = []
    for peer in peers:
        for row in peer.produto.to_pylist():
            if row["tipo_produto"] != "carta":
                continue
            produto_rows.append(
                {
                    "group_id": peer.group_id,
                    "product_id": row["product_id"],
                    "nome": row["nome"],
                    "tipo_produto": row["tipo_produto"],
                    "raridade": row["raridade"],
                    "numero": row["numero"],
                    "image_url": row["image_url"],
                    "url": row["url"],
                }
            )
    produto_rows.sort(key=lambda r: (r["group_id"], r["product_id"]))
    cartas = {(r["group_id"], r["product_id"]) for r in produto_rows}
    if len(cartas) != len(produto_rows):
        raise ValueError("Silver da turma tem produto duplicado")

    fato_rows = _fato_rows(window, peers, cartas, own_data)

    datas = datas_na_janela or {}
    colecao_rows = []
    for peer in peers:
        lancamento = {
            r["group_id"]: r["data_lancamento"] for r in peer.colecao.to_pylist()
        }.get(peer.group_id)
        colecao_rows.append(
            _colecao_row(
                peer.group_id,
                names,
                lancamento,
                own_group_id,
                datas.get(
                    peer.group_id,
                    len({r["data"] for r in peer.preco_diario.to_pylist()
                         if window.start <= r["data"] <= window.end}),
                ),
                "incluida",
                None,
            )
        )
    for exclusion in exclusions:
        colecao_rows.append(
            _colecao_row(
                exclusion.group_id,
                names,
                None,
                own_group_id,
                datas.get(exclusion.group_id, 0),
                "excluida",
                exclusion.motivo,
            )
        )
    colecao_rows.sort(key=lambda r: r["group_id"])

    return aplicar_coorte_p3({
        "fato_preco_turma": pa.Table.from_pylist(fato_rows, schema=FATO_SCHEMA),
        "dim_produto_turma": pa.Table.from_pylist(
            produto_rows, schema=PRODUTO_SCHEMA
        ),
        "dim_colecao_turma": pa.Table.from_pylist(
            colecao_rows, schema=COLECAO_SCHEMA
        ),
    })


def aplicar_coorte_p3(tables: dict[str, pa.Table]) -> dict[str, pa.Table]:
    """Preenche a coorte da pergunta 3 em `dim_colecao_turma`.

    A coleção com menos de 10 cartas na coorte sai só da pergunta 3: a
    situação não muda e ela segue nas perguntas 4 e 5.
    """
    connection = duckdb.connect(":memory:")
    try:
        for name in ("fato_preco_turma", "dim_produto_turma"):
            connection.register(name, tables[name])
        cartas = dict(query_coorte_p3_turma(connection).fetchall())
    finally:
        connection.close()

    rows = []
    for row in tables["dim_colecao_turma"].to_pylist():
        if row["situacao"] == "incluida":
            total = int(cartas.get(row["group_id"], 0))
            row["cartas_coorte_p3"] = total
            row["motivo_exclusao_p3"] = (
                MOTIVO_COORTE_P3 if total < MINIMO_COORTE_P3 else None
            )
        rows.append(row)
    return {
        **tables,
        "dim_colecao_turma": pa.Table.from_pylist(rows, schema=COLECAO_SCHEMA),
    }


def _colecao_row(group_id, names, lancamento, own_group_id, datas, situacao, motivo):
    nome = names.get(group_id, {})
    return {
        "group_id": group_id,
        "sigla": nome.get("sigla", str(group_id)),
        "nome": nome.get("nome", str(group_id)),
        "data_lancamento": lancamento,
        "e_aluno": group_id == own_group_id,
        "datas_na_janela": datas,
        "situacao": situacao,
        "motivo_exclusao": motivo,
        "cartas_coorte_p3": None,
        "motivo_exclusao_p3": None,
    }


OWN_PREFIX = "gold/group_id=24587/turma/"


class WriteOutsidePrefixError(ValueError):
    """Tentativa de gravar fora de `gold/group_id=24587/turma/`."""


class OwnPrefixWriter:
    """Único ponto de escrita no S3 da extensão (RNF-06).

    Só grava sob `gold/group_id=24587/turma/`. Não existe método de remoção
    nem de cópia, e o cliente não fica exposto.
    """

    __slots__ = ("_client", "_bucket")

    def __init__(self, client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def put(self, key: str, body: bytes) -> None:
        if (
            not key.startswith(OWN_PREFIX)
            or len(key) == len(OWN_PREFIX)
            or ".." in key.split("/")
            or "\\" in key
        ):
            raise WriteOutsidePrefixError(
                f"escrita recusada fora de {OWN_PREFIX}: {key!r}"
            )
        self._client.put_object(Bucket=self._bucket, Key=key, Body=body)


def persist_turma(
    own_writer: OwnPrefixWriter,
    tables: dict[str, pa.Table],
    duckdb_path: str | Path = "turma.duckdb",
) -> list[str]:
    """Grava as três tabelas no S3 e cria o `turma.duckdb` por troca atômica.

    O banco novo nasce em arquivo temporário ao lado do definitivo e só
    substitui o anterior no fim; uma falha antes disso o preserva.
    """
    if set(tables) != set(TABLE_SCHEMAS):
        raise ValueError("A turma exige exatamente as três tabelas da turma")
    for name, schema in TABLE_SCHEMAS.items():
        if tables[name].schema != schema:
            raise ValueError(f"A tabela {name} tem schema inválido")
    final_path = Path(duckdb_path)
    if final_path.name == "gold.duckdb":
        raise ValueError("A fase da turma nunca grava no gold.duckdb")

    final_path.parent.mkdir(parents=True, exist_ok=True)
    temp_db = final_path.with_name(final_path.name + ".tmp")
    parquet_dir = Path(tempfile.mkdtemp(prefix="tcg-turma-"))
    keys: list[str] = []
    try:
        temp_db.unlink(missing_ok=True)
        parquet_paths = {}
        for name in TABLE_SCHEMAS:
            parquet_paths[name] = parquet_dir / f"{name}.parquet"
            pq.write_table(tables[name], parquet_paths[name])

        connection = duckdb.connect(str(temp_db))
        try:
            for name, parquet_path in parquet_paths.items():
                connection.execute(
                    f'CREATE TABLE "{name}" AS SELECT * FROM read_parquet(?)',
                    [str(parquet_path)],
                )
        finally:
            connection.close()

        for name, parquet_path in parquet_paths.items():
            key = f"{OWN_PREFIX}{name}.parquet"
            own_writer.put(key, parquet_path.read_bytes())
            keys.append(key)

        os.replace(temp_db, final_path)
    finally:
        temp_db.unlink(missing_ok=True)
        shutil.rmtree(parquet_dir, ignore_errors=True)
    return keys
