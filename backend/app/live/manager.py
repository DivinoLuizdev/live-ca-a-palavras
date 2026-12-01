"""Serviço de monitoramento da live — independente da interface.

Fluxo: provedor -> emit() (dedupe + filtro de coordenadas) -> fila -> consumidor -> Engine.submit().
Reconecta automaticamente com espera progressiva (2 s … 60 s) e registra estado/erros.
"""
import asyncio
import time
from collections import OrderedDict
from typing import Dict, Optional, Type

from ..coords import find_attempt
from ..db import Store
from ..engine import Attempt, Engine
from .base import ChatMessage, LiveProvider
from .tiktok import TikTokProvider

PROVIDERS: Dict[str, Type[LiveProvider]] = {"tiktok": TikTokProvider}


class LiveManager:
    def __init__(self, engine: Engine, store: Store, providers: Optional[Dict[str, Type[LiveProvider]]] = None):
        self.engine, self.store = engine, store
        self.providers = providers or PROVIDERS
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=2000)
        self._seen: "OrderedDict[str, None]" = OrderedDict()
        self._task: Optional[asyncio.Task] = None
        self._consumer: Optional[asyncio.Task] = None
        self._provider: Optional[LiveProvider] = None
        self.status = {"state": "disconnected", "platform": None, "target": None, "since": None,
                       "detail": None, "reconnects": 0, "comments": 0, "attempts": 0}

    # ---------- ciclo de vida ----------
    async def start(self) -> None:
        self._consumer = asyncio.create_task(self._consume())
        cfg = self.store.get("live")
        if cfg and cfg.get("autoconnect") and cfg.get("platform") in self.providers:
            self.engine.add_log("INFO", f"Reconectando à live salva: {cfg['platform']} {cfg['target']}")
            await self.connect(cfg["platform"], cfg["target"])

    async def shutdown(self) -> None:
        await self._cancel_supervisor()
        if self._consumer:
            self._consumer.cancel()

    async def connect(self, platform: str, target: str) -> None:
        if platform not in self.providers:
            raise ValueError(f"plataforma não suportada: {platform}")
        target = target.strip()
        if not target:
            raise ValueError("informe o usuário/canal da transmissão")
        await self._cancel_supervisor()
        self.store.set("live", {"platform": platform, "target": target, "autoconnect": True})
        self.status.update(state="connecting", platform=platform, target=target, since=time.time(),
                           detail=None, reconnects=0)
        self._task = asyncio.create_task(self._supervise(platform, target))

    async def disconnect(self) -> None:
        cfg = self.store.get("live") or {}
        self.store.set("live", {**cfg, "autoconnect": False})
        await self._cancel_supervisor()
        self.status.update(state="disconnected", since=time.time(), detail=None)
        self.engine.add_log("INFO", "Live desconectada manualmente")

    async def _cancel_supervisor(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        self._task = None

    def _on_state(self, state: str, detail: Optional[str]) -> None:
        self.status.update(state=state, detail=detail, since=time.time())
        self.engine.add_log("INFO", f"Live: {state}" + (f" ({detail})" if detail else ""))

    # ---------- supervisão com reconexão ----------
    async def _supervise(self, platform: str, target: str) -> None:
        backoff = 2.0
        while True:
            provider = self._provider = self.providers[platform]()
            started, detail = time.time(), None
            try:
                await provider.run(target, self.emit, self._on_state)
                detail = "conexão encerrada pela plataforma (transmissão terminou ou caiu)"
                self.engine.add_log("WARNING", f"Live: {detail}")
            except asyncio.CancelledError:
                await provider.stop()
                raise
            except Exception as e:  # noqa: BLE001
                detail = f"{type(e).__name__}: {e}"
                self.engine.add_log("ERROR", f"Live: falha de conexão — {detail}")
            await provider.stop()
            if time.time() - started > 60:
                backoff = 2.0
            self.status.update(state="reconnecting", detail=f"{detail}. Nova tentativa em {int(backoff)} s",
                               since=time.time(), reconnects=self.status["reconnects"] + 1)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)

    # ---------- entrada de comentários ----------
    async def emit(self, msg: ChatMessage) -> None:
        key = f"{msg.platform}:{msg.msg_id}"
        if key in self._seen:
            return  # duplicado
        self._seen[key] = None
        if len(self._seen) > 20000:
            for _ in range(5000):
                self._seen.popitem(last=False)
        self.status["comments"] += 1
        parsed = find_attempt(msg.text)
        if not parsed:
            return
        if self.queue.full():
            self.queue.get_nowait()
        self.queue.put_nowait(Attempt(msg.platform, msg.user_id, msg.username, parsed[0], parsed[1], time.time()))

    async def _consume(self) -> None:
        while True:
            attempt = await self.queue.get()
            self.status["attempts"] += 1
            try:
                await self.engine.submit(attempt)
            except Exception as e:  # noqa: BLE001
                self.engine.add_log("ERROR", f"Erro ao processar tentativa: {e}")
