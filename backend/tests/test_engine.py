import pytest
from app.db import Store
from app.engine import Attempt, Engine, Hub

# 6x6 com palavras nas 8 direções (cada uma isolada)
GRID = ["GATOXX",
        "XXXXXX",
        "XXXXXX",
        "XXXXXX",
        "XXXXXX",
        "XXXXXX"]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make_words(words):
    async def provider(theme, count, max_len, store, rng):
        return list(words), "offline"
    return provider


async def make_engine(store=None, words=("GATO", "LOBO", "URSO"), clock=None, **settings):
    clock = clock or Clock()
    e = Engine(store or Store(":memory:"), Hub(), clock=clock, words_provider=make_words(words))
    e.update_settings({"rows": 10, "cols": 10, "word_count": len(words), "intermission_seconds": 0,
                       "duration_seconds": 60, **settings})
    await e.start()
    return e, clock


def attempt_for(e, word, user="ana", reverse=False, at=None):
    cells = next(w["cells"] for w in e.round["words"] if w["word"] == word)
    s, f = (cells[-1], cells[0]) if reverse else (cells[0], cells[-1])
    return Attempt("t", user, user, tuple(s), tuple(f), at if at is not None else e.clock() + 1)


async def test_correct_wrong_duplicate_and_colors():
    e, _ = await make_engine()
    before = list(e.round["grid"])
    wrong = Attempt("t", "u1", "bia", (0, 0), (0, 2), e.clock() + 1)
    assert (await e.submit(wrong))["status"] == "wrong"
    assert e.round["found"] == [] and e.round["grid"] == before
    r1 = await e.submit(attempt_for(e, "GATO"))
    r2 = await e.submit(attempt_for(e, "LOBO", "bia", reverse=True))  # início/fim invertidos também valem
    assert r1["status"] == r2["status"] == "correct" and r1["color"] != r2["color"]
    assert (await e.submit(attempt_for(e, "GATO", "carlos")))["status"] == "duplicate"
    s = e.public_state()["round"]
    assert (s["found_count"], s["remaining_count"], s["total"], s["participants"]) == (2, 1, 3, 2)
    gato = next(f for f in s["found"] if f["word"] == "GATO")
    assert gato["user"] == "ana" and len(gato["cells"]) == 4 and gato["color"] == r1["color"]
    assert "words" not in s  # lista oculta não vai para o público


async def test_every_direction_is_validated():
    from app.generator import DIRECTIONS
    e, _ = await make_engine(words=("GATO", "LOBO", "URSO", "ONCA", "TATU", "CAJU", "PATO", "RATO"),
                             rows=14, cols=14)
    dirs = {(w["cells"][1][0] - w["cells"][0][0], w["cells"][1][1] - w["cells"][0][1]) for w in e.round["words"]}
    assert len(dirs) >= 4 and dirs <= set(DIRECTIONS)
    for i, w in enumerate(e.round["words"]):
        assert (await e.submit(attempt_for(e, w["word"], f"u{i}", reverse=bool(i % 2))))["status"] == "correct"


async def test_completion_starts_new_round_and_resets():
    e, _ = await make_engine()
    first = e.round["id"]
    for w in [x["word"] for x in e.round["words"]]:
        await e.submit(attempt_for(e, w))
    assert e.round["id"] == first + 1
    s = e.public_state()["round"]
    assert s["found_count"] == 0 and s["participants"] == 0 and s["remaining_count"] == s["total"]
    assert e.public_state()["phase_ends_at"] == pytest.approx(e.clock() + 60)


async def test_old_round_comments_are_rejected():
    e, clock = await make_engine()
    old = attempt_for(e, "GATO", at=clock() - 5)
    assert (await e.submit(old))["status"] == "ignored"
    assert e.round["found"] == []


async def test_timer_timeout_and_intermission():
    e, clock = await make_engine(intermission_seconds=5)
    first = e.round["id"]
    clock.t += 59
    await e.tick()
    assert e.round["status"] == "active"
    clock.t += 2
    await e.tick()
    st = e.public_state()
    assert st["phase"] == "intermission" and st["round"]["end_reason"] == "timeout" and len(st["round"]["missed"]) == 3
    assert (await e.submit(attempt_for(e, "GATO")))["status"] == "ignored"
    clock.t += 6
    await e.tick()
    assert e.round["id"] == first + 1 and e.round["status"] == "active"


async def test_pause_freezes_timer_and_resume():
    e, clock = await make_engine()
    clock.t += 20
    await e.set_running(False)
    clock.t += 500
    await e.tick()
    assert e.round["status"] == "active" and e.remaining == pytest.approx(40)
    assert (await e.submit(attempt_for(e, "GATO")))["status"] == "ignored"
    await e.set_running(True)
    assert e.deadline == pytest.approx(clock.t + 40)


async def test_state_survives_restart():
    store = Store(":memory:")
    e, clock = await make_engine(store=store)
    await e.submit(attempt_for(e, "GATO"))
    e2 = Engine(store, Hub(), clock=clock, words_provider=make_words(["GATO"]))
    await e2.start()
    assert e2.round["id"] == e.round["id"] and [f["word"] for f in e2.round["found"]] == ["GATO"]
    assert e2.deadline == e.deadline
