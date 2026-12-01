import pytest
from app.coords import col_index, col_label, find_attempt, path_cells


@pytest.mark.parametrize("text", ["A1-A7", "a1-a7", "A1 - A7", "A1 a A7", "A1 até A7", "A1:A7", "A1->A7", "A1→A7",
                                  "A1 A7", "achei! A1-A7 :)", "A01-A07", "a1 a7"])
def test_formats_accepted(text):
    assert find_attempt(text) == ((0, 0), (6, 0))


def test_multi_letter_columns_and_rows():
    assert find_attempt("AA10-AA15") == ((9, 26), (14, 26))
    assert col_label(26) == "AA" and col_label(0) == "A" and col_index("AB") == 27


@pytest.mark.parametrize("text", ["oi pessoal", "A1", "123-456", "banana2023-abc", "", "A0-A5"])
def test_non_attempts(text):
    assert find_attempt(text) is None


def test_path_all_directions():
    assert path_cells((0, 0), (0, 3)) == [(0, 0), (0, 1), (0, 2), (0, 3)]
    assert path_cells((3, 0), (0, 0))[-1] == (0, 0)
    assert path_cells((0, 0), (3, 3))[2] == (2, 2)
    assert path_cells((3, 3), (0, 0))[1] == (2, 2)
    assert path_cells((0, 3), (3, 0))[1] == (1, 2)
    assert path_cells((0, 0), (2, 1)) is None
