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
SELECAO_TURMA_SQL = Path(__file__).with_name("selecao_turma.sql").read_text(
    encoding="utf-8"
)


def query_selecao_turma(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    """Acabamento fixado por carta: (group_id, product_id, acabamento)."""
    return connection.execute(
        "WITH "
        + SELECAO_TURMA_SQL
        + " SELECT group_id, product_id, acabamento FROM acabamento_fixo"
        " ORDER BY group_id, product_id"
    )


def query_coorte_p3_turma(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    """Cartas na coorte da pergunta 3 por coleção: (group_id, cartas)."""
    return connection.execute(
        "WITH "
        + SELECAO_TURMA_SQL
        + " SELECT group_id, COUNT(*) AS cartas FROM coorte_p3"
        " GROUP BY group_id ORDER BY group_id"
    )


def query_pergunta_3(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    """Pergunta 3: coleção × dia, só coleções com coorte mínima."""
    body = Path(__file__).with_name("pergunta_3.sql").read_text(encoding="utf-8")
    return connection.execute("WITH " + SELECAO_TURMA_SQL + ",\n" + body)


def query_pergunta_4_turma(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    """Pergunta 4 por coleção: coleção × raridade, sem usar a coorte da P3."""
    body = Path(__file__).with_name("pergunta_4_turma.sql").read_text(
        encoding="utf-8"
    )
    return connection.execute("WITH " + SELECAO_TURMA_SQL + ",\n" + body)


def query_pergunta_5(
    connection: duckdb.DuckDBPyConnection,
) -> duckdb.DuckDBPyConnection:
    """Pergunta 5: carta × (retorno, volatilidade); Code Card não é excluída."""
    body = Path(__file__).with_name("pergunta_5.sql").read_text(encoding="utf-8")
    return connection.execute("WITH " + SELECAO_TURMA_SQL + ",\n" + body)
