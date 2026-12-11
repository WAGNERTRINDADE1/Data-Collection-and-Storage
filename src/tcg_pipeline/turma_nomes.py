"""Nomes das coleções da turma (ADR-009, RF-22)."""

from collections.abc import Mapping

TURMA_SIGLAS: dict[int, str] = {
    23381: "TEF",
    23473: "TWM",
    23529: "SFA",
    23537: "SCR",
    23651: "SSP",
    23821: "PRE",
    24073: "JTG",
    24269: "DRI",
    24325: "BLK",
    24326: "WHT",
    24380: "MEG",
    24448: "PFL",
    24541: "ASC",
    24587: "POR",
    24655: "CRI",
    24688: "PBL",
    24722: "30C",
}


def resolve_nome(group_id: int, colecao: Mapping[str, object] | None) -> dict:
    """Sigla da tabela fixa e nome da `silver/colecao`.

    Grupo fora da tabela usa sigla e nome da `silver/colecao`; sem
    `silver/colecao`, só o id.
    """
    colecao = colecao or {}
    sigla = TURMA_SIGLAS.get(group_id) or colecao.get("sigla") or str(group_id)
    nome = colecao.get("nome") or str(group_id)
    return {"group_id": group_id, "sigla": str(sigla), "nome": str(nome)}
