"""Interpretação de coordenadas digitadas pelos espectadores.

Convenção do tabuleiro: colunas = letras (A, B, … Z, AA…) e linhas = números (1…).
"A1-A7" = começa na coluna A, linha 1 e termina na coluna A, linha 7.
"""
import re
from typing import List, Optional, Tuple

Cell = Tuple[int, int]  # (linha, coluna), base 0

# Separadores aceitos entre início e fim (ou nenhum): - -> – — → => > : .. até ate a to
_PAIR = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z]{1,2})0*(\d{1,2})\s*"
    r"(?:-+>?|–|—|→|=>|>|:|\.\.|até|ate|a|to)?\s*"
    r"([A-Za-z]{1,2})0*(\d{1,2})(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def col_index(label: str) -> int:
    n = 0
    for ch in label.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def col_label(index: int) -> str:
    index += 1
    out = ""
    while index > 0:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def find_attempt(text: str) -> Optional[Tuple[Cell, Cell]]:
    """Procura o primeiro par de coordenadas no texto. Retorna ((lin,col),(lin,col)) base 0."""
    m = _PAIR.search(text or "")
    if not m:
        return None
    c1, r1, c2, r2 = m.groups()
    r1, r2 = int(r1), int(r2)
    if r1 < 1 or r2 < 1:
        return None
    return (r1 - 1, col_index(c1)), (r2 - 1, col_index(c2))


def path_cells(start: Cell, end: Cell) -> Optional[List[Cell]]:
    """Células do início ao fim; None se não formarem linha reta (H, V ou diagonal 45°)."""
    (r1, c1), (r2, c2) = start, end
    dr, dc = r2 - r1, c2 - c1
    if not (dr == 0 or dc == 0 or abs(dr) == abs(dc)):
        return None
    n = max(abs(dr), abs(dc))
    sr, sc = (dr > 0) - (dr < 0), (dc > 0) - (dc < 0)
    return [(r1 + sr * i, c1 + sc * i) for i in range(n + 1)]
