"""Contraste WCAG dos pares texto/fundo do dashboard nos temas claro e escuro."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dashboard"))

from estilo import TEMAS  # noqa: E402

TEXTO_NORMAL = 4.5
TEXTO_GRANDE_OU_GRAFICO = 3.0


def _rgb(cor):
    cor = cor.lstrip("#")
    return tuple(int(cor[i : i + 2], 16) for i in (0, 2, 4))


def _luminancia(rgb):
    def canal(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao_de_contraste(frente, fundo):
    """Razão WCAG 2.x entre duas cores (hex ou tupla RGB)."""
    f = _rgb(frente) if isinstance(frente, str) else frente
    b = _rgb(fundo) if isinstance(fundo, str) else fundo
    claro, escuro = sorted((_luminancia(f), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def _sobre(cor_alfa, fundo):
    """Cor com transparência composta sobre um fundo opaco."""
    cor, alfa = cor_alfa
    c, f = _rgb(cor), _rgb(fundo)
    return tuple(round(alfa * c[i] + (1 - alfa) * f[i]) for i in range(3))


def _pares(tema):
    p = TEMAS[tema]
    fundos_app = list(p["fundo_app"])
    superficies = [_sobre(p["superficie"], f) for f in fundos_app]
    for rotulo in ("texto", "secundario"):
        for i, f in enumerate(fundos_app):
            yield f"{rotulo} sobre o fundo da página ({i})", p[rotulo], f, TEXTO_NORMAL
        for i, s in enumerate(superficies):
            yield f"{rotulo} sobre o card ({i})", p[rotulo], s, TEXTO_NORMAL
    for rotulo in ("verde", "vermelho"):  # seta e valor em R$ da alta e da baixa
        for i, s in enumerate(superficies):
            yield f"{rotulo} (alta/baixa) sobre o card ({i})", p[rotulo], s, TEXTO_NORMAL
        for i, f in enumerate(fundos_app):
            yield f"{rotulo} (alta/baixa) sobre a página ({i})", p[rotulo], f, TEXTO_NORMAL
    for i, f in enumerate(fundos_app):
        yield f"link sobre a página ({i})", p["link"], f, TEXTO_NORMAL
        yield f"destaque da POR sobre a página ({i})", p["destaque"], f, TEXTO_GRANDE_OU_GRAFICO
        yield f"linhas neutras sobre a página ({i})", p["neutro"], f, TEXTO_GRANDE_OU_GRAFICO
    yield "linhas neutras sobre o fundo do Streamlit", p["neutro"], p["fundo"], TEXTO_GRANDE_OU_GRAFICO


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_contraste_wcag_dos_pares_texto_fundo_nos_dois_temas(tema):
    falhas = []
    for rotulo, frente, fundo, minimo in _pares(tema):
        razao = razao_de_contraste(frente, fundo)
        if razao < minimo:
            falhas.append(f"{rotulo}: {razao:.2f} < {minimo}")

    assert not falhas, f"tema {tema}:\n" + "\n".join(falhas)


def test_razao_de_contraste_segue_a_formula_wcag():
    assert razao_de_contraste("#000000", "#ffffff") == pytest.approx(21.0)
    assert razao_de_contraste("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert razao_de_contraste("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)
