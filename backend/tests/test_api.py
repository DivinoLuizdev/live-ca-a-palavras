import time

from app.main import create_app
from fastapi.testclient import TestClient


async def provider(theme, count, max_len, store, rng):
    return ["GATO", "LOBO", "URSO"], "offline"


def test_websocket_realtime_and_admin_flow(tmp_path):
    app = create_app(db_path=tmp_path / "t.sqlite3", background=False, words_provider=provider)
    with TestClient(app) as client:
        eng = app.state.engine
        with client.websocket_connect("/ws") as ws1, client.websocket_connect("/ws") as ws2:
            for ws in (ws1, ws2):
                m = ws.receive_json()
                assert m["type"] == "state" and m["data"]["round"]["total"] == 3
            w = eng.round["words"][0]
            s, f = w["cells"][0], w["cells"][-1]
            from app.coords import col_label
            text = f"{col_label(s[1])}{s[0] + 1}-{col_label(f[1])}{f[0] + 1}"
            r = client.post("/api/admin/test-attempt", json={"username": "Zé", "text": text})
            assert r.json()["status"] == "correct"
            for ws in (ws1, ws2):  # os DOIS clientes recebem a atualização em tempo real
                kinds = {ws.receive_json()["type"], ws.receive_json()["type"]}
                assert kinds == {"found", "state"}
        st = client.get("/api/state").json()
        assert st["round"]["found_count"] == 1 and st["round"]["found"][0]["user"] == "Zé"
        assert client.post("/api/admin/pause").json()["ok"]
        assert client.get("/api/state").json()["phase"] == "paused"
        assert client.post("/api/admin/test-attempt", json={"text": "olá"}).status_code == 400
        a = client.get("/api/admin/state").json()
        assert a["players"][0]["name"] == "Zé" and a["live"]["state"] == "disconnected"


def test_admin_token(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "segredo")
    app = create_app(db_path=tmp_path / "t.sqlite3", background=False, words_provider=provider)
    with TestClient(app) as client:
        assert client.get("/api/admin/state").status_code == 401
        assert client.get("/api/admin/state", headers={"X-Admin-Token": "segredo"}).status_code == 200
        assert client.get("/api/state").status_code == 200  # público continua aberto
