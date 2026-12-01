"""Motor do jogo: rodadas, temporizador, validação de tentativas e difusão de estado."""
import asyncio
import logging
import random
import time
from collections import deque
from dataclasses import dataclass
from typing import Awaitable, Callable, Deque, Dict, List, Optional, Set, Tuple

from . import dictionary
from .coords import Cell, col_label, path_cells
from .db import Store
from .generator import GenerationError, build_board

log = logging.getLogger("lws.engine")

PALETTE = ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#c77dff", "#ff924c", "#2ec4b6", "#f15bb5",
           "#00bbf9", "#90be6d", "#e76f51", "#7b9cff", "#d4a017", "#43aa8b", "#ef476f", "#9b5de5",
           "#06d6a0", "#f77f00", "#4cc9f0", "#b5179e", "#a7c957", "#e5989b", "#118ab2", "#ee6c4d"]

DEFAULTS = {"rows": 20, "cols": 20, "word_count": 15, "theme": "geral", "duration_seconds": 1800,
            "font_scale": 1.0, "gap": 2, "intermission_seconds": 8, "title": "Caça-Palavras ao Vivo"}
LIMITS = {"rows": (5, 40), "cols": (5, 40), "word_count": (1, 60), "duration_seconds": (30, 14400),
          "font_scale": (0.5, 1.6), "gap": (0, 12), "intermission_seconds": (0, 120)}

WordsProvider = Callable[[str, int, int, Store, random.Random], Awaitable[Tuple[List[str], str]]]


@dataclass
class Attempt:
    platform: str
    user_id: str
    username: str
    start: Cell   # (linha, coluna) base 0
    end: Cell
    received_at: float
    source: str = "live"  # "live" ou "manual" (teste feito pelo admin)


class Hub:
    """Difunde mensagens para todos os clientes WebSocket (uma fila limitada por cliente)."""

    def __init__(self):
        self.clients: Set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self.clients.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.clients.discard(q)

    def publish(self, msg: dict) -> None:
        for q in list(self.clients):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            q.put_nowait(msg)


class Engine:
    def __init__(self, store: Store, hub: Hub, clock: Callable[[], float] = time.time,
                 words_provider: Optional[WordsProvider] = None, rng: Optional[random.Random] = None):
        self.store, self.hub, self.clock = store, hub, clock
        self.rng = rng or random.Random()
        self.words_provider = words_provider or dictionary.pick_words
        self.lock = asyncio.Lock()
        self.settings = {**DEFAULTS, **(store.get("settings") or {})}
        self.round: Optional[dict] = store.get("round")
        self.running: bool = store.get("running", True)
        t = store.get("timer") or {}
        self.deadline: Optional[float] = t.get("deadline")    # fim da fase atual (jogando/intervalo)
        self.remaining: Optional[float] = t.get("remaining")  # segundos restantes quando pausado
        self.generating = False
        self.logs: Deque[dict] = deque(maxlen=300)

    # ---------- utilidades ----------
    def add_log(self, level: str, msg: str) -> None:
        self.logs.append({"t": self.clock(), "level": level, "msg": msg})
        getattr(log, level.lower() if level.lower() in ("info", "warning", "error") else "info")(msg)

    def _save(self) -> None:
        self.store.set("round", self.round)
        self.store.set("running", self.running)
        self.store.set("timer", {"deadline": self.deadline, "remaining": self.remaining})

    def phase(self) -> str:
        if self.generating:
            return "generating"
        if not self.round:
            return "empty"
        if not self.running:
            return "paused"
        return "playing" if self.round["status"] == "active" else "intermission"

    def _theme_label(self, theme: str) -> str:
        return dictionary.THEMES.get(theme, dictionary.THEMES["geral"])["label"]

    # ---------- ciclo de vida ----------
    async def start(self) -> None:
        if not self.round:
            await self.new_round("inicial")
        else:
            self.add_log("INFO", f"Estado restaurado: rodada {self.round['id']} ({self.phase()})")
            self.broadcast()

    async def new_round(self, reason: str = "manual") -> None:
        async with self.lock:
            await self._new_round(reason)

    async def _new_round(self, reason: str) -> None:
        s = self.settings
        self.generating = True
        self.broadcast()
        try:
            words, source = await self.words_provider(s["theme"], s["word_count"], max(s["rows"], s["cols"]),
                                                      self.store, self.rng)
            try:
                board = build_board(words, s["rows"], s["cols"], self.rng)
            except GenerationError as e:
                self.add_log("WARNING", f"Geração falhou ({e}); tentando com menos palavras")
                board = build_board(words[: max(1, len(words) // 2)], s["rows"], s["cols"], self.rng)
        finally:
            self.generating = False
        rid = int(self.store.get("round_counter", 0)) + 1
        self.store.set("round_counter", rid)
        now = self.clock()
        self.round = {
            "id": rid, "theme": s["theme"], "rows": s["rows"], "cols": s["cols"], "grid": board["grid"],
            "words": board["words"], "found": [], "players": {}, "status": "active", "end_reason": None,
            "started_at": now, "duration": s["duration_seconds"], "title": s["title"],
        }
        if self.running:
            self.deadline, self.remaining = now + s["duration_seconds"], None
        else:
            self.deadline, self.remaining = None, float(s["duration_seconds"])
        self._save()
        dropped = f", {len(board['dropped'])} não couberam" if board["dropped"] else ""
        self.add_log("INFO", f"Nova rodada #{rid} ({reason}): {len(board['words'])} palavras, tema "
                             f"{self._theme_label(s['theme'])}, dicionário: {source}{dropped}")
        self.broadcast()

    async def _end_round(self, reason: str) -> None:
        r = self.round
        if not r or r["status"] != "active":
            return
        r["status"], r["end_reason"] = "ended", reason
        now = self.clock()
        finders = sorted({f["user"] for f in r["found"]})
        self.store.add_history(round_id=r["id"], theme=r["theme"], total=len(r["words"]), found=len(r["found"]),
                               reason=reason, started=r["started_at"], ended=now, finders=finders)
        wait = self.settings["intermission_seconds"]
        self.add_log("INFO", f"Rodada #{r['id']} encerrada ({reason}): {len(r['found'])}/{len(r['words'])}")
        if wait <= 0:
            await self._new_round("automática")
            return
        if self.running:
            self.deadline, self.remaining = now + wait, None
        else:
            self.deadline, self.remaining = None, float(wait)
        self._save()
        self.broadcast()

    async def tick(self) -> None:
        """Chamado periodicamente: encerra rodada por tempo ou inicia a próxima após o intervalo."""
        if not (self.running and self.deadline and self.round) or self.clock() < self.deadline:
            return
        async with self.lock:
            if not (self.running and self.deadline and self.round) or self.clock() < self.deadline:
                return
            if self.round["status"] == "active":
                await self._end_round("timeout")
            else:
                await self._new_round("automática")

    # ---------- controle ----------
    async def set_running(self, running: bool) -> None:
        async with self.lock:
            if running == self.running:
                return
            now = self.clock()
            if running:
                self.deadline = now + (self.remaining if self.remaining is not None else 0)
                self.remaining = None
            else:
                self.remaining = max(0.0, (self.deadline or now) - now)
                self.deadline = None
            self.running = running
            self._save()
            self.add_log("INFO", "Jogo retomado" if running else "Jogo pausado")
            self.broadcast()

    def update_settings(self, patch: dict) -> dict:
        new = dict(self.settings)
        for k, v in patch.items():
            if k not in DEFAULTS or v is None:
                continue
            if k == "theme":
                if v in dictionary.THEMES:
                    new[k] = v
            elif k == "title":
                new[k] = str(v)[:60] or DEFAULTS["title"]
            else:
                lo, hi = LIMITS[k]
                v = float(v) if k == "font_scale" else int(v)
                new[k] = max(lo, min(hi, v))
        self.settings = new
        self.store.set("settings", new)
        self.add_log("INFO", "Configurações atualizadas (linhas/colunas/palavras/tema valem na próxima rodada)")
        self.broadcast()
        return new

    # ---------- tentativas ----------
    async def submit(self, a: Attempt) -> dict:
        async with self.lock:
            r = self.round
            if not r or r["status"] != "active" or not self.running or self.generating:
                return {"status": "ignored", "reason": "sem rodada ativa"}
            if a.received_at < r["started_at"]:
                return {"status": "ignored", "reason": "comentário de rodada anterior"}
            key = f"{a.platform}:{a.user_id}"
            player = r["players"].setdefault(key, {"name": a.username, "attempts": 0, "hits": 0})
            player["name"] = a.username
            player["attempts"] += 1
            cells = path_cells(a.start, a.end)
            rows, cols = r["rows"], r["cols"]
            inside = all(0 <= x < rows and 0 <= y < cols for x, y in (a.start, a.end))
            if not inside or cells is None:
                return {"status": "wrong", "reason": "coordenadas inválidas"}
            text = "".join(r["grid"][x][y] for x, y in cells)
            found_words = {f["word"] for f in r["found"]}
            for w in r["words"]:
                if len(w["word"]) == len(text) and text in (w["word"], w["word"][::-1]):
                    if w["word"] in found_words:
                        return {"status": "duplicate", "word": w["word"]}
                    color = PALETTE[len(r["found"]) % len(PALETTE)]
                    rec = {"word": w["word"], "cells": w["cells"], "color": color, "user": a.username,
                           "user_key": key, "at": self.clock(), "source": a.source}
                    r["found"].append(rec)
                    player["hits"] += 1
                    self.add_log("INFO", f"{a.username} achou {w['word']} "
                                         f"({len(r['found'])}/{len(r['words'])}){' [teste manual]' if a.source == 'manual' else ''}")
                    self._save()
                    self.hub.publish({"type": "found", "data": {"word": w["word"], "user": a.username, "color": color}})
                    self.broadcast()
                    if len(r["found"]) == len(r["words"]):
                        await self._end_round("completed")
                    return {"status": "correct", "word": w["word"], "color": color}
            self._save()
            return {"status": "wrong", "reason": "não é uma palavra escondida"}

    # ---------- estado ----------
    def public_state(self) -> dict:
        now, r = self.clock(), self.round
        out = {"server_time": now, "phase": self.phase(), "settings": {
            "font_scale": self.settings["font_scale"], "gap": self.settings["gap"], "title": self.settings["title"]},
            "round": None, "phase_ends_at": self.deadline, "phase_remaining": self.remaining}
        if r:
            found = [{"word": f["word"], "cells": f["cells"], "color": f["color"], "user": f["user"]}
                     for f in r["found"]]
            done = {f["word"] for f in r["found"]}
            out["round"] = {
                "id": r["id"], "title": r["title"], "theme": self._theme_label(r["theme"]), "rows": r["rows"],
                "cols": r["cols"], "grid": r["grid"], "total": len(r["words"]), "found_count": len(found),
                "remaining_count": len(r["words"]) - len(found), "duration": r["duration"],
                "participants": sum(1 for p in r["players"].values() if p["hits"] > 0),
                "status": r["status"], "end_reason": r["end_reason"], "found": found,
                "missed": ([{"word": w["word"], "cells": w["cells"]} for w in r["words"] if w["word"] not in done]
                           if r["status"] == "ended" else []),
            }
        return out

    def admin_state(self) -> dict:
        r = self.round
        players = []
        if r:
            players = sorted(({"name": p["name"], "attempts": p["attempts"], "hits": p["hits"]}
                              for p in r["players"].values()), key=lambda p: (-p["hits"], -p["attempts"]))
        answers = []
        if r:
            by_word = {f["word"]: f for f in r["found"]}
            for w in r["words"]:
                (r0, c0), (r1, c1) = w["cells"][0], w["cells"][-1]
                f = by_word.get(w["word"])
                answers.append({"word": w["word"], "coords": f"{col_label(c0)}{r0 + 1}-{col_label(c1)}{r1 + 1}",
                                "found": bool(f), "user": f["user"] if f else None, "color": f["color"] if f else None})
        return {"answers": answers, "settings": self.settings, "themes": {k: v["label"] for k, v in dictionary.THEMES.items()},
                "state": self.public_state(), "players": players, "history": self.store.history(10),
                "logs": list(self.logs)[-120:]}

    def broadcast(self) -> None:
        self.hub.publish({"type": "state", "data": self.public_state()})
