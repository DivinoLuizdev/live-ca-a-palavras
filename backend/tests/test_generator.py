import random

import pytest
from app.dictionary import THEMES
from app.generator import DIRECTIONS, build_board, count_occurrences, normalize, validate_board


def test_normalize():
    assert normalize("Coração") == "CORACAO" and normalize("pão") == "PAO" and normalize("guarda-chuva") == ""


@pytest.mark.parametrize("rows,cols,n", [(20, 20, 15), (10, 10, 8), (12, 25, 20), (40, 40, 60), (8, 8, 6)])
def test_boards_are_valid_and_contain_all_words(rows, cols, n):
    rng = random.Random(rows * cols)
    words = [normalize(w) for w in THEMES["geral"]["words"] + THEMES["animais"]["words"]]
    from app.generator import conflicts
    chosen = []
    for w in words:
        if 4 <= len(w) <= max(rows, cols) and not conflicts(w, chosen):
            chosen.append(w)
    board = build_board(chosen[:n], rows, cols, rng)
    grid = [list(r) for r in board["grid"]]
    assert len(grid) == rows and all(len(r) == cols for r in grid)
    assert not validate_board(grid, board["words"])
    for p in board["words"]:
        assert "".join(grid[r][c] for r, c in p["cells"]) == p["word"]
        assert count_occurrences(grid, p["word"]) == 1
    assert len(board["words"]) >= min(n, 6)


def test_all_eight_directions_are_used():
    seen = set()
    words = [normalize(w) for w in THEMES["animais"]["words"] if len(normalize(w)) >= 5][:16]
    for seed in range(10):
        b = build_board(words, 20, 20, random.Random(seed))
        for p in b["words"]:
            (r0, c0), (r1, c1) = p["cells"][0], p["cells"][1]
            seen.add((r1 - r0, c1 - c0))
    assert seen == set(DIRECTIONS)
