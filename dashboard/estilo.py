"""Estilo compartilhado das páginas do dashboard, para o tema claro e o escuro.

As cores abaixo são as únicas que o CSS fixa. O teste
`tests/turma/test_contraste_tema.py` calcula a razão de contraste WCAG de cada
par texto/fundo nos dois temas (4,5:1 para texto normal, 3:1 para texto grande
e elementos gráficos).

O Streamlit 1.68 não expõe variáveis CSS do tema para o app principal, então o
tema vem de `st.context.theme.type`. Quando ele ainda não é conhecido (primeira
carga da sessão), o CSS traz os dois temas e escolhe pelo esquema de cores do
sistema. Os gráficos Plotly não fixam texto, grade nem fundo: o Streamlit os
colore pelo tema ativo.
"""

import streamlit as st

# fundo: cor de fundo padrão do Streamlit no tema; fundo_app: cor(es) da página
# com o nosso CSS; superficie: cor e opacidade dos cards sobre fundo_app.
TEMAS = {
    "claro": {
        "fundo": "#ffffff",
        "fundo_app": ("#f8faf7", "#edf3ef"),
        "superficie": ("#ffffff", 0.72),
        "linha": "#dce5df",
        "texto": "#20352d",
        "secundario": "#56685f",
        "verde": "#1b6b43",
        "vermelho": "#b3261e",
        "link": "#1b6b43",
        "destaque": "#c85e45",
        "neutro": "#808080",
    },
    "escuro": {
        "fundo": "#0e1117",
        "fundo_app": ("#0e1117", "#0e1117"),
        "superficie": ("#ffffff", 0.06),
        "linha": "#3a404a",
        "texto": "#fafafa",
        "secundario": "#b6bdb9",
        "verde": "#5fd38d",
        "vermelho": "#ff8a80",
        "link": "#7ee0ad",
        "destaque": "#c85e45",
        "neutro": "#808080",
    },
}

_FONTES = (
    "@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;"
    "600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');"
)


def _regras(tema: str) -> str:
    p = TEMAS[tema]
    cor, alfa = p["superficie"]
    r, g, b = (int(cor.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    pagina = (
        f"linear-gradient(145deg, {p['fundo_app'][0]} 0%, {p['fundo_app'][1]} 100%)"
        if tema == "claro"
        else "transparent"
    )
    return f"""
    :root {{
        --ink: {p['texto']};
        --muted: {p['secundario']};
        --line: {p['linha']};
        --surface: rgba({r},{g},{b},{alfa});
        --up: {p['verde']};
        --down: {p['vermelho']};
        --link: {p['link']};
        --coral: {p['destaque']};
    }}
    .stApp {{
        background: {pagina};
        color: var(--ink);
        font-family: "DM Sans", "Avenir Next", sans-serif;
    }}
    [data-testid="stHeader"] {{ background: transparent; }}
    .block-container {{ max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem; }}
    h1, h2, h3 {{ color: var(--ink); letter-spacing: 0; }}
    h1 {{ font-weight: 700; }}
    [data-testid="stMetric"] {{
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 6px;
        padding: 14px 16px;
    }}
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"] {{ color: var(--ink); }}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) {{
        color: var(--up) !important;
    }}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) {{
        color: var(--down) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] {{
        border-color: var(--line);
        border-radius: 6px;
        background: var(--surface);
    }}
    div[data-testid="stRadio"] > label {{ color: var(--muted); }}
    [data-baseweb="tab-list"] button[role="tab"] {{ color: var(--muted); }}
    [data-baseweb="tab-list"] button[role="tab"][aria-selected="true"] {{ color: var(--ink); }}
    [data-testid="stMarkdownContainer"] a {{ color: var(--link) !important; }}
"""


def tema_atual() -> str | None:
    """`claro`, `escuro` ou None quando o Streamlit ainda não informou o tema."""
    try:
        tipo = st.context.theme.type
    except Exception:
        return None
    return {"light": "claro", "dark": "escuro"}.get(tipo)


def montar_css(tema: str | None) -> str:
    if tema in TEMAS:
        regras = _regras(tema)
    else:
        regras = (
            _regras("claro")
            + "\n    @media (prefers-color-scheme: dark) {"
            + _regras("escuro")
            + "    }\n"
        )
    return f"<style>\n    {_FONTES}{regras}    </style>"


def aplicar_estilo() -> None:
    st.markdown(montar_css(tema_atual()), unsafe_allow_html=True)
