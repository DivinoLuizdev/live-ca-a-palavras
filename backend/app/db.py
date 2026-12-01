"""Persistência SQLite simples: chave/valor JSON, cache do dicionário e histórico."""
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Optional, Union


class Store:
    def __init__(self, path: Union[str, Path]):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS dict_cache(word TEXT PRIMARY KEY, valid INTEGER NOT NULL, ts REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS history(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, round_id INTEGER, theme TEXT, total INTEGER,
                    found INTEGER, reason TEXT, started REAL, ended REAL, finders TEXT);
                """
            )
            self.conn.commit()

    def get(self, key: str, default: Any = None) -> Any:
        with self.lock:
            row = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key: str, value: Any) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )
            self.conn.commit()

    def cache_get(self, word: str) -> Optional[bool]:
        with self.lock:
            row = self.conn.execute("SELECT valid FROM dict_cache WHERE word=?", (word,)).fetchone()
        return None if row is None else bool(row[0])

    def cache_set(self, word: str, valid: bool) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO dict_cache(word,valid,ts) VALUES(?,?,?) "
                "ON CONFLICT(word) DO UPDATE SET valid=excluded.valid, ts=excluded.ts",
                (word, int(valid), time.time()),
            )
            self.conn.commit()

    def add_history(self, **r: Any) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO history(round_id,theme,total,found,reason,started,ended,finders) VALUES(?,?,?,?,?,?,?,?)",
                (r["round_id"], r["theme"], r["total"], r["found"], r["reason"], r["started"], r["ended"],
                 json.dumps(r["finders"], ensure_ascii=False)),
            )
            self.conn.commit()

    def history(self, limit: int = 10) -> list:
        with self.lock:
            rows = self.conn.execute(
                "SELECT round_id,theme,total,found,reason,started,ended FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        keys = ["round_id", "theme", "total", "found", "reason", "started", "ended"]
        return [dict(zip(keys, r)) for r in rows]
