"""Dados e figuras da página da turma (só lê `turma.duckdb`, sem S3)."""

import os
from pathlib import Path
from typing import Any

import duckdb
import plotly.graph_objects as go

from tcg_pipeline.dashboard_data import (
    _normalize_currency,
    _records,
    format_money,
    format_number,
    format_percent,
)
from tcg_pipeline.queries import (
    query_pergunta_3,
    query_pergunta_4_turma,
    query_pergunta_5,
)

DashboardRow = dict[str, Any]

HIGHLIGHT_COLOR = "#c85e45"
_LAYOUT = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(0,0,0,0)",
    "font": {"family": "DM Sans, sans-serif"},
}


# Ordem fixa das raridades conhecidas: a mesma raridade recebe sempre a mesma
# cor, em qualquer coleção. As desconhecidas entram depois, em ordem alfabética.
RARITY_ORDER = [
    "Common",
    "Uncommon",
    "Rare",
    "Double Rare",
    "Ultra Rare",
    "Illustration Rare",
    "Special Illustration Rare",
    "Hyper Rare",
    "Mega Hyper Rare",
    "ACE SPEC Rare",
    "Black White Rare",
    "Shiny Rare",
    "Radiant Rare",
    "Amazing Rare",
    "Promo",
]
# 20 cores bem separadas (Tableau 10 e dez complementares).
_RARITY_PALETTE = [
    "#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
    "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
    "#1b3a5c", "#8c1d40", "#2d6a4f", "#7b4bb7", "#00b4d8",
    "#c9a227", "#d1495b", "#6c757d", "#a3c14a", "#e07a5f",
]


def _extra_color(index: int) -> str:
    """Cor adicional por ângulo áureo, para além da paleta fixa."""
    hue = (index * 137.508) % 360
    chroma, lightness = 0.55, 0.5
    # HSL -> RGB
    c = (1 - abs(2 * lightness - 1)) * chroma
    x = c * (1 - abs((hue / 60) % 2 - 1))
    m = lightness - c / 2
    sector = int(hue // 60)
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][sector]
    return "#{:02x}{:02x}{:02x}".format(
        *(round((value + m) * 255) for value in (r, g, b))
    )


def rarity_colors(rarities) -> dict[str, str]:
    """Uma cor distinta por raridade, em ordem fixa e estável.

    Cada raridade conhecida tem sempre a mesma cor (pela posição em
    `RARITY_ORDER`), em qualquer coleção ou subconjunto. As desconhecidas
    recebem, em ordem alfabética, as cores que sobram da paleta e depois
    cores geradas, sem repetir nenhuma.
    """
    present = set(rarities)
    colors: dict[str, str] = {}
    for position, name in enumerate(RARITY_ORDER):
        if name in present:
            colors[name] = _RARITY_PALETTE[position]
    spare = _RARITY_PALETTE[len(RARITY_ORDER):]
    used = set(colors.values()) | set(_RARITY_PALETTE[: len(RARITY_ORDER)])
    extra = 0
    for name in sorted(present - set(RARITY_ORDER)):
        if spare:
            color = spare.pop(0)
        else:
            color = _extra_color(extra)
            extra += 1
            while color in used:
                color = _extra_color(extra)
                extra += 1
        used.add(color)
        colors[name] = color

    def order(name: str) -> tuple[bool, int, str]:
        known = name in RARITY_ORDER
        return (not known, RARITY_ORDER.index(name) if known else 0, name)

    return {name: colors[name] for name in sorted(colors, key=order)}


STUDENT_GROUP_ID = 24587


# 20 cores para as coleções, sem tons de coral (reservado à coleção do aluno).
_COLLECTION_PALETTE = [
    "#2f7156", "#4e79a7", "#edc948", "#7b4bb7", "#00b4d8",
    "#9c755f", "#76b7b2", "#b07aa1", "#1b3a5c", "#a3c14a",
    "#6c757d", "#c9a227", "#59a14f", "#ff9da7", "#8c1d40",
    "#3b3b98", "#f28e2b", "#bab0ac", "#547d9a", "#83a47b",
]


def collection_colors(group_ids) -> dict[int, str]:
    """Uma cor distinta por coleção, em ordem fixa pelo `group_id`.

    A coleção do aluno recebe sempre a cor de destaque. As demais seguem a
    paleta na ordem crescente de `group_id`; além de 20 coleções, as cores
    são geradas sem repetir nenhuma. A página calcula o mapa uma vez, com
    todas as coleções, e o usa nas perguntas 3 e 5.
    """
    colors: dict[int, str] = {}
    used = {HIGHLIGHT_COLOR}
    extra = 0
    others = iter(_COLLECTION_PALETTE)
    for group_id in sorted(set(group_ids)):
        if group_id == STUDENT_GROUP_ID:
            colors[group_id] = HIGHLIGHT_COLOR
            continue
        color = next(others, None)
        while color is None or color in used:
            color = _extra_color(extra)
            extra += 1
        used.add(color)
        colors[group_id] = color
    return colors


def get_turma_database_path() -> Path:
    configured_path = os.getenv("TURMA_DB_PATH")
    if configured_path:
        return Path(configured_path).expanduser().resolve()
    return Path(__file__).resolve().parents[2] / "turma.duckdb"


def missing_turma_message(database_path: Path) -> str:
    return (
        f"Não encontrei o banco da turma em {database_path}. Rode "
        "`python -m tcg_pipeline.cli rebuild --responsavel ...` e tente novamente."
    )


def open_turma_database(
    database_path: Path | None = None,
) -> duckdb.DuckDBPyConnection:
    resolved_path = (
        Path(database_path).expanduser().resolve()
        if database_path is not None
        else get_turma_database_path()
    )
    if not resolved_path.is_file():
        raise FileNotFoundError(missing_turma_message(resolved_path))
    return duckdb.connect(str(resolved_path), read_only=True)


def _pick(row: DashboardRow, name: str, currency: str) -> Any:
    return row[f"{name}_{currency.lower()}"]


def get_turma_pergunta_3_data(connection, currency: str = "BRL") -> list[DashboardRow]:
    currency = _normalize_currency(currency)
    rows = _records(query_pergunta_3(connection))
    first_usd: dict[int, float] = {}
    for row in sorted(rows, key=lambda r: (r["group_id"], r["data"])):
        row["valor"] = _pick(row, "valor", currency)
        if currency == "BRL":
            row["indice"] = row["indice_base_100"]
            continue
        base = first_usd.setdefault(row["group_id"], row["valor_usd"])
        row["indice"] = (
            row["valor_usd"] / base * 100 if base and row["valor_usd"] is not None else None
        )
    return rows


def get_turma_pergunta_4_data(connection, currency: str = "BRL") -> list[DashboardRow]:
    currency = _normalize_currency(currency)
    rows = _records(query_pergunta_4_turma(connection))
    for row in rows:
        row["valor"] = _pick(row, "valor", currency)
    return rows


def get_turma_pergunta_5_data(connection, currency: str = "BRL") -> list[DashboardRow]:
    currency = _normalize_currency(currency)
    rows = _records(query_pergunta_5(connection))
    for row in rows:
        row["retorno"] = _pick(row, "retorno", currency)
        row["volatilidade"] = _pick(row, "volatilidade", currency)
    return rows


def get_turma_limites_data(connection) -> DashboardRow:
    first, last = connection.execute(
        "SELECT MIN(data), MAX(data) FROM fato_preco_turma"
    ).fetchone()
    colecoes = _records(
        connection.execute(
            "SELECT group_id, sigla, nome, e_aluno, situacao, datas_na_janela, "
            "motivo_exclusao, motivo_exclusao_p3 "
            "FROM dim_colecao_turma ORDER BY group_id"
        )
    )
    return {
        "data_inicial": first,
        "data_final": last,
        "colecoes": colecoes,
        "excluidas": [
            {"group_id": c["group_id"], "sigla": c["sigla"], "motivo": c["motivo_exclusao"]}
            for c in colecoes
            if c["situacao"] == "excluida"
        ],
        "fora_da_pergunta_3": [
            {"group_id": c["group_id"], "sigla": c["sigla"], "motivo": c["motivo_exclusao_p3"]}
            for c in colecoes
            if c["situacao"] == "incluida" and c["motivo_exclusao_p3"]
        ],
    }


def _motivo_exibido(motivo: str) -> str:
    """Troca o termo interno `coorte` pelo texto do dashboard; o dado gravado não muda."""
    return motivo.replace("na coorte", "no conjunto fixo de cartas")


def build_turma_avisos(limits: DashboardRow) -> DashboardRow:
    """Textos do bloco "Limites do dado da turma" (RF-32).

    Só usa dados já lidos do `turma.duckdb`: nada de endpoint, chave ou
    caminho local.
    """
    first, last = limits["data_inicial"], limits["data_final"]
    days = (last - first).days + 1
    colecoes = [
        f"**{c['sigla']}** · {c['nome']}: {c['datas_na_janela']} datas na janela"
        for c in limits["colecoes"]
    ]
    excluidas = [
        f"**{e['sigla']}**: excluída da turma — {e['motivo']}"
        for e in limits["excluidas"]
    ]
    fora = [
        f"**{e['sigla']}**: fora da pergunta 3 — {_motivo_exibido(e['motivo'])} "
        "(segue nas perguntas 4 e 5)"
        for e in limits["fora_da_pergunta_3"]
    ]
    return {
        "janela": (
            f"Janela comum: {first:%d/%m/%Y} a {last:%d/%m/%Y} "
            f"({days} dias de calendário)."
        ),
        "colecoes": colecoes,
        "excluidas": excluidas,
        "fora_pergunta_3": fora,
        "avisos": [
            f"Série curta: a janela tem só {days} dias; retornos e "
            "volatilidades de poucas datas são pouco informativos.",
            "A silver dos colegas não foi auditada: os preços são usados como "
            "foram publicados, só com a conferência do contrato de colunas e "
            "da moeda.",
            "O rótulo de data de cada coleção foi aceito como está e pode "
            "diferir entre coleções: o preço de data=D pode ser o da "
            "atualização de D-1.",
            "Colunas extras na silver dos colegas, como cadastro_retroativo, "
            "são ignoradas.",
            "A PTAX tem base 100 no primeiro dia da janela "
            f"({first:%d/%m/%Y}); as coleções que começam depois têm a base "
            "100 numa data posterior e, nessa data, a PTAX já pode estar "
            "diferente de 100.",
        ],
        "pergunta_5": (
            "Série curta na pergunta 5: poucas observações por carta (mínimo "
            "de 3) e retornos diários só entre datas consecutivas de "
            "calendário; trate os resultados como indicativos."
        ),
    }


def _ordered_by_student(rows: list[DashboardRow]) -> list[str]:
    """Siglas com a coleção do aluno primeiro, as demais em ordem alfabética."""
    student = {r["sigla"] for r in rows if r["e_aluno"]}
    others = sorted({r["sigla"] for r in rows} - student)
    return sorted(student) + others


def build_question_3_figure(
    rows: list[DashboardRow],
    currency: str = "BRL",
    colors: dict[int, str] | None = None,
) -> go.Figure:
    figure = go.Figure()
    siglas = _ordered_by_student(rows)
    colors = colors or collection_colors(r["group_id"] for r in rows)
    for sigla in siglas:
        group = sorted((r for r in rows if r["sigla"] == sigla), key=lambda r: r["data"])
        is_student = group[0]["e_aluno"]
        color = colors[group[0]["group_id"]]
        figure.add_trace(
            go.Scatter(
                x=[r["data"] for r in group],
                y=[r["indice"] for r in group],
                mode="lines+markers",
                name=sigla,
                line={"color": color, "width": 5 if is_student else 2},
                marker={"size": 9 if is_student else 6},
                opacity=1.0 if is_student else 0.8,
                customdata=[
                    [format_money(r["valor"], currency), r["cartas_coorte"]] for r in group
                ],
                hovertemplate=(
                    "%{x|%d/%m/%Y}<br>Índice: %{y:.2f}<br>Valor do conjunto fixo: "
                    "%{customdata[0]} (%{customdata[1]} cartas)"
                    "<extra>%{fullData.name}</extra>"
                ),
            )
        )
    ptax = {}
    for row in rows:
        ptax.setdefault(row["data"], (row["ptax_cotacao"], row["indice_ptax_base_100"]))
    dates = sorted(ptax)
    figure.add_trace(
        go.Scatter(
            x=dates,
            y=[ptax[d][1] for d in dates],
            mode="lines+markers",
            name="PTAX (base 100)",
            line={"color": "#808080", "width": 2, "dash": "dash"},
            marker={"size": 5},
            customdata=[[format_number(ptax[d][0], 4)] for d in dates],
            hovertemplate=(
                "%{x|%d/%m/%Y}<br>Índice: %{y:.2f}<br>PTAX venda: "
                "R$ %{customdata[0]}<extra>PTAX</extra>"
            ),
        )
    )
    figure.add_hline(y=100, line_dash="dot", line_color="#808080", opacity=0.8)
    figure.update_layout(
        **_LAYOUT,
        height=430,
        margin={"l": 16, "r": 20, "t": 20, "b": 10},
        hovermode="closest",
        legend={"orientation": "h", "y": 1.14, "x": 0},
        xaxis={"title": None, "showgrid": False, "type": "date", "tickformat": "%d/%m",
               "dtick": 86_400_000, "hoverformat": "%d/%m/%Y"},
        yaxis={"title": f"Índice do conjunto fixo em {currency} (base 100)", "gridcolor": "rgba(128,128,128,.25)"},
    )
    return figure


def _q4_label(group: list[DashboardRow]) -> str:
    first = group[0]
    sigla = f"<b>{first['sigla']}</b>" if first["e_aluno"] else first["sigla"]
    return (
        f"{sigla} · {first['cartas_necessarias_80']} cartas p/ 80% · "
        f"{first['cartas_fora']} fora"
    )


def build_question_4_turma_figure(
    rows: list[DashboardRow], currency: str = "BRL"
) -> go.Figure:
    siglas = _ordered_by_student(rows)
    groups = {s: [r for r in rows if r["sigla"] == s] for s in siglas}
    labels = {s: _q4_label(g) for s, g in groups.items()}
    colors = rarity_colors(r["raridade"] for r in rows)
    rarities = list(colors)
    figure = go.Figure()
    for rarity in rarities:
        values, texts, custom = [], [], []
        for sigla in siglas:
            row = next((r for r in groups[sigla] if r["raridade"] == rarity), None)
            percent = row["participacao_percentual"] if row else 0.0
            values.append(percent)
            texts.append(f"{format_number(percent, 1)}%" if percent > 3.0 else "")
            custom.append(
                [
                    format_number(percent),
                    format_money(row["valor"], currency) if row else "—",
                    row["cartas_raridade"] if row else 0,
                ]
            )
        figure.add_trace(
            go.Bar(
                name=rarity,
                x=values,
                y=[labels[s] for s in siglas],
                orientation="h",
                visible=True,
                marker_color=colors[rarity],
                showlegend=True,
                text=texts,
                textposition="inside",
                insidetextanchor="middle",
                customdata=custom,
                hovertemplate=(
                    f"{rarity}<br>%{{customdata[0]}}% do valor<br>"
                    "%{customdata[1]} · %{customdata[2]} cartas<extra></extra>"
                ),
            )
        )
    figure.update_layout(
        **_LAYOUT,
        barmode="stack",
        height=max(220, 70 + 48 * len(siglas)) + 26 * -(-len(rarities) // 5),
        margin={"l": 12, "r": 18, "t": 14, "b": 12 + 26 * -(-len(rarities) // 5)},
        legend={"orientation": "h", "y": -0.08, "yanchor": "top", "x": 0,
                "traceorder": "normal"},
        xaxis={"range": [0, 100], "ticksuffix": "%", "title": None},
        yaxis={"autorange": "reversed", "title": None, "showgrid": False},
    )
    return figure


def build_question_5_figure(
    rows: list[DashboardRow],
    currency: str = "BRL",
    colors: dict[int, str] | None = None,
):
    """Dispersão risco × retorno; None quando nenhuma carta atende às regras."""
    if not rows:
        return None
    figure = go.Figure()
    colors = colors or collection_colors(r["group_id"] for r in rows)
    for sigla in _ordered_by_student(rows):
        group = [r for r in rows if r["sigla"] == sigla]
        is_student = group[0]["e_aluno"]
        color = colors[group[0]["group_id"]]
        figure.add_trace(
            go.Scatter(
                x=[r["volatilidade"] for r in group],
                y=[r["retorno"] for r in group],
                mode="markers",
                name=sigla,
                marker={"color": color, "size": 11 if is_student else 8,
                        "line": {"width": 1, "color": "rgba(128,128,128,.7)"}},
                customdata=[[r["nome"], r["image_url"], r["url"]] for r in group],
                text=[format_percent(r["retorno"]) for r in group],
                hovertemplate=(
                    "%{customdata[0]}<br>Retorno: %{text}<br>"
                    "Volatilidade: %{x:.2f}%<extra>%{fullData.name}</extra>"
                ),
            )
        )
    figure.add_hline(y=0, line_dash="dot", line_color="#808080", opacity=0.8)
    figure.update_layout(
        **_LAYOUT,
        height=470,
        margin={"l": 16, "r": 20, "t": 20, "b": 10},
        legend={"orientation": "h", "y": 1.12, "x": 0},
        xaxis={"title": f"Volatilidade diária em {currency} (desvio-padrão amostral, %)",
               "gridcolor": "rgba(128,128,128,.25)", "ticksuffix": "%"},
        yaxis={"title": f"Retorno do período em {currency}", "gridcolor": "rgba(128,128,128,.25)",
               "ticksuffix": "%"},
    )
    return figure
