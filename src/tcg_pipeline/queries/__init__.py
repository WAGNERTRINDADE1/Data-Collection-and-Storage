from pathlib import Path

import duckdb


def query_pergunta_1(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    query_path = Path(__file__).with_name("pergunta_1.sql")
    return connection.execute(query_path.read_text(encoding="utf-8"))


def query_pergunta_2(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    query_path = Path(__file__).with_name("pergunta_2.sql")
    return connection.execute(query_path.read_text(encoding="utf-8"))


def query_pergunta_4(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    query_path = Path(__file__).with_name("pergunta_4.sql")
    return connection.execute(query_path.read_text(encoding="utf-8"))
