"""Estilo compartilhado das páginas do dashboard.

O CSS é uma cópia do bloco de estilo do `app.py`, que não foi alterado.
"""

import streamlit as st

CSS = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
    :root {
        --ink: #20352d;
        --muted: #64766d;
        --line: #dce5df;
        --paper: #f5f8f5;
        --green: #2f7156;
        --coral: #c85e45;
        --gold: #c88b2f;
    }
    .stApp {
        background: linear-gradient(145deg, #f8faf7 0%, #edf3ef 100%);
        color: var(--ink);
        font-family: "DM Sans", "Avenir Next", sans-serif;
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem; }
    h1, h2, h3 { color: var(--ink); letter-spacing: 0; }
    h1 { font-weight: 700; }
    [data-testid="stMetric"] {
        background: rgba(255,255,255,.72);
        border: 1px solid var(--line);
        border-radius: 6px;
        padding: 14px 16px;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: var(--line);
        border-radius: 6px;
        background: rgba(255,255,255,.74);
    }
    div[data-testid="stRadio"] > label { color: var(--muted); }
    a { color: var(--green) !important; }
    </style>
"""


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
