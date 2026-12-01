"""Aplicação FastAPI: API pública/admin, WebSocket e servidor do frontend compilado."""
import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config
from .coords import find_attempt
from .db import Store
from .engine import Attempt, Engine, Hub
from .live.manager import LiveManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


class SettingsPatch(BaseModel):
    rows: Optional[int] = None
    cols: Optional[int] = None
    word_count: Optional[int] = None
    theme: Optional[str] = None
    duration_seconds: Optional[int] = None
    font_scale: Optional[float] = None
    gap: Optional[int] = None
    intermission_seconds: Optional[int] = None
    title: Optional[str] = None
    new_round: bool = False  # aplicar já, iniciando nova rodada


class LiveConnect(BaseModel):
    platform: str = "tiktok"
    target: str


class ManualAttempt(BaseModel):
    username: str = "Teste admin"
    text: str


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    token = config.admin_token()
    if token and x_admin_token != token:
        raise HTTPException(status_code=401, detail="token de administrador inválido")


def create_app(db_path=None, background: bool = True, words_provider=None, clock=time.time) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = Store(db_path or config.DB_PATH)
        hub = Hub()
        engine = Engine(store, hub, clock=clock, words_provider=words_provider)
        live = LiveManager(engine, store)
        app.state.store, app.state.hub, app.state.engine, app.state.live = store, hub, engine, live
        await engine.start()
        tasks = []
        if background:
            async def ticker():
                n = 0
                while True:
                    await asyncio.sleep(0.5)
                    try:
                        await engine.tick()
                        n += 1
                        if n % 10 == 0:  # a cada 5 s reenvia o estado (sincroniza relógio dos clientes)
                            engine.broadcast()
                    except Exception as e:  # noqa: BLE001
                        engine.add_log("ERROR", f"Erro no temporizador: {e}")
            tasks.append(asyncio.create_task(ticker()))
            await live.start()
        yield
        for t in tasks:
            t.cancel()
        await live.shutdown()

    app = FastAPI(title="Live Word Search", lifespan=lifespan)

    def eng() -> Engine:
        return app.state.engine

    @app.get("/api/health")
    async def health():
        return {"ok": True, "phase": eng().phase()}

    @app.get("/api/state")
    async def state():
        return eng().public_state()

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        q = app.state.hub.subscribe()
        try:
            await websocket.send_json({"type": "state", "data": eng().public_state()})

            async def sender():
                while True:
                    await websocket.send_json(await q.get())

            send_task = asyncio.create_task(sender())
            try:
                while True:
                    await websocket.receive_text()  # mantém a conexão e detecta desconexão
            finally:
                send_task.cancel()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            app.state.hub.unsubscribe(q)

    # ---------------- administração ----------------
    @app.get("/api/admin/state", dependencies=[Depends(require_admin)])
    async def admin_state():
        return {**eng().admin_state(), "live": app.state.live.status,
                "token_required": bool(config.admin_token())}

    @app.post("/api/admin/start", dependencies=[Depends(require_admin)])
    async def start():
        await eng().set_running(True)
        return {"ok": True}

    @app.post("/api/admin/pause", dependencies=[Depends(require_admin)])
    async def pause():
        await eng().set_running(False)
        return {"ok": True}

    @app.post("/api/admin/new-round", dependencies=[Depends(require_admin)])
    async def new_round():
        await eng().new_round("manual")
        return {"ok": True}

    @app.post("/api/admin/settings", dependencies=[Depends(require_admin)])
    async def settings(p: SettingsPatch):
        patch = p.model_dump(exclude={"new_round"})
        s = eng().update_settings(patch)
        if p.new_round:
            await eng().new_round("manual (novas configurações)")
        return s

    @app.post("/api/admin/live/connect", dependencies=[Depends(require_admin)])
    async def live_connect(c: LiveConnect):
        try:
            await app.state.live.connect(c.platform, c.target)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return app.state.live.status

    @app.post("/api/admin/live/disconnect", dependencies=[Depends(require_admin)])
    async def live_disconnect():
        await app.state.live.disconnect()
        return app.state.live.status

    @app.post("/api/admin/test-attempt", dependencies=[Depends(require_admin)])
    async def test_attempt(m: ManualAttempt):
        """Teste manual do admin (registrado como origem 'manual'; não vem da live)."""
        parsed = find_attempt(m.text)
        if not parsed:
            raise HTTPException(status_code=400, detail="não encontrei coordenadas no texto (ex.: A1-A7)")
        res = await eng().submit(Attempt("manual", f"manual:{m.username}", m.username, parsed[0], parsed[1],
                                         time.time(), source="manual"))
        return res

    dist = config.FRONTEND_DIST
    if Path(dist).exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    else:
        @app.get("/")
        async def no_frontend():
            return JSONResponse({"detail": "Frontend não compilado. Rode ./run.sh (requer Node) ou 'npm run build' em frontend/."})

    return app


app = create_app()
