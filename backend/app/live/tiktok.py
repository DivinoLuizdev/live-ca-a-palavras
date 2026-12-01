"""Provedor TikTok Live via biblioteca Node `tiktok-live-connector` (conexão real; sem comentários simulados).

O Python inicia `node_bridge/bridge.mjs` como subprocesso e lê eventos JSON linha a linha.
Requer Node.js 18+ e `npm install` em live/node_bridge (o run.sh faz isso).
"""
import asyncio
import json
import shutil
from pathlib import Path

from .base import ChatMessage, Emit, LiveProvider, OnState

BRIDGE_DIR = Path(__file__).parent / "node_bridge"


class TikTokProvider(LiveProvider):
    name = "tiktok"

    def __init__(self) -> None:
        self.proc = None

    async def run(self, target: str, emit: Emit, on_state: OnState) -> None:
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node.js não encontrado (instale Node 18+ para usar o TikTok Live)")
        if not (BRIDGE_DIR / "node_modules" / "tiktok-live-connector").exists():
            raise RuntimeError("dependência ausente: rode 'npm install' em backend/app/live/node_bridge")
        self.proc = proc = await asyncio.create_subprocess_exec(
            node, "bridge.mjs", target.strip(), cwd=str(BRIDGE_DIR),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            limit=1024 * 1024)
        last_err = ""
        error_msg = None

        async def drain_stderr():
            nonlocal last_err
            async for line in proc.stderr:
                last_err = line.decode(errors="replace").strip() or last_err

        err_task = asyncio.create_task(drain_stderr())
        try:
            async for raw in proc.stdout:
                try:
                    ev = json.loads(raw)
                except ValueError:
                    continue
                kind = ev.get("type")
                if kind == "chat":
                    await emit(ChatMessage("tiktok", str(ev["id"]), str(ev["userId"]), str(ev["username"]),
                                           str(ev.get("text", ""))))
                elif kind == "state":
                    on_state(ev["state"], ev.get("detail"))
                elif kind == "error":
                    error_msg = ev.get("message")
            code = await proc.wait()
        finally:
            err_task.cancel()
        if error_msg or code not in (0, None):
            raise RuntimeError(error_msg or f"ponte Node encerrou com código {code}: {last_err}")

    async def stop(self) -> None:
        p = self.proc
        if p and p.returncode is None:
            try:
                p.terminate()
                await asyncio.wait_for(p.wait(), 3)
            except Exception:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
