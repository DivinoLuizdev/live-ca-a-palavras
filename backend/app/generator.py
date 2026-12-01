"""Geração e validação do tabuleiro de caça-palavras."""
import random
import unicodedata
from typing import Dict, List, Optional, Tuple

# (delta_linha, delta_coluna): horizontal, vertical, diagonais e todas as inversas
DIRECTIONS = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)]

# Frequência aproximada de letras do português para preencher vazios com aparência natural
_FREQ = {
    "A": 14, "E": 11, "O": 10, "S": 7, "R": 6, "I": 6, "N": 5, "D": 5, "M": 4, "U": 4, "T": 4, "C": 4,
    "L": 3, "P": 3, "V": 2, "G": 1.3, "H": 1.2, "Q": 1.2, "B": 1, "F": 1, "Z": 0.5, "J": 0.4, "X": 0.3,
    "K": 0.2, "W": 0.1, "Y": 0.1,
}
_LETTERS = list(_FREQ)
_WEIGHTS = list(_FREQ.values())


class GenerationError(Exception):
    pass


def normalize(word: str) -> str:
    """Remove acentos/caracteres especiais. Retorna '' se sobrar algo que não seja letra A-Z."""
    decomp = unicodedata.normalize("NFD", word.strip())
    base = "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn").upper()
    return base if base.isascii() and base.isalpha() else ""


def conflicts(word: str, others: List[str]) -> bool:
    """Palavra contida em outra (ou no reverso) geraria ocorrências duplicadas no tabuleiro."""
    rev = word[::-1]
    for o in others:
        if o == word:
            return True
        if word in o or rev in o or o in word or o[::-1] in word:
            return True
    return False


def place_words(words: List[str], rows: int, cols: int, rng: random.Random, max_tries: int = 400):
    grid: List[List[Optional[str]]] = [[None] * cols for _ in range(rows)]
    placed: List[Dict] = []
    failed: List[str] = []
    prefs = DIRECTIONS[:]
    rng.shuffle(prefs)
    for idx, w in enumerate(sorted(words, key=len, reverse=True)):
        n, ok = len(w), False
        for t in range(max_tries):
            dr, dc = prefs[idx % 8] if t < max_tries // 2 else rng.choice(DIRECTIONS)
            r0, c0 = rng.randrange(rows), rng.randrange(cols)
            re_, ce_ = r0 + dr * (n - 1), c0 + dc * (n - 1)
            if not (0 <= re_ < rows and 0 <= ce_ < cols):
                continue
            cells = [(r0 + dr * i, c0 + dc * i) for i in range(n)]
            if all(grid[r][c] in (None, ch) for (r, c), ch in zip(cells, w)):
                for (r, c), ch in zip(cells, w):
                    grid[r][c] = ch
                placed.append({"word": w, "cells": [list(x) for x in cells]})
                ok = True
                break
        if not ok:
            failed.append(w)
    return grid, placed, failed


def count_occurrences(grid: List[List[str]], word: str) -> int:
    """Quantas posições distintas (conjuntos de células) formam a palavra, em qualquer direção."""
    rows, cols, n = len(grid), len(grid[0]), len(word)
    found = set()
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != word[0]:
                continue
            for dr, dc in DIRECTIONS:
                re_, ce_ = r + dr * (n - 1), c + dc * (n - 1)
                if not (0 <= re_ < rows and 0 <= ce_ < cols):
                    continue
                if all(grid[r + dr * i][c + dc * i] == word[i] for i in range(n)):
                    found.add(frozenset((r + dr * i, c + dc * i) for i in range(n)))
    return len(found)


def validate_board(grid: List[List[Optional[str]]], placements: List[Dict]) -> List[str]:
    errors: List[str] = []
    for row in grid:
        for ch in row:
            if ch is None or not (len(ch) == 1 and "A" <= ch <= "Z"):
                errors.append("célula inválida ou vazia")
                return errors
    for p in placements:
        spelled = "".join(grid[r][c] for r, c in p["cells"])
        if spelled != p["word"]:
            errors.append(f"{p['word']}: não está no caminho registrado")
        elif count_occurrences(grid, p["word"]) != 1:
            errors.append(f"{p['word']}: aparece mais de uma vez")
    return errors


def build_board(words: List[str], rows: int, cols: int, rng: Optional[random.Random] = None) -> Dict:
    """Retorna {"grid": [str], "words": [{"word","cells"}], "dropped": [...]}; lança GenerationError."""
    rng = rng or random.Random()
    words = [w for w in dict.fromkeys(words) if 2 <= len(w) <= max(rows, cols)]
    if not words:
        raise GenerationError("nenhuma palavra utilizável para este tamanho de tabuleiro")
    for _ in range(25):
        base, placed, failed = place_words(words, rows, cols, rng)
        if not placed:
            continue
        for _ in range(40):
            grid = [row[:] for row in base]
            for r in range(rows):
                for c in range(cols):
                    if grid[r][c] is None:
                        grid[r][c] = rng.choices(_LETTERS, _WEIGHTS)[0]
            if not validate_board(grid, placed):
                return {"grid": ["".join(r) for r in grid], "words": placed, "dropped": failed}
    raise GenerationError("não foi possível gerar um tabuleiro válido")
