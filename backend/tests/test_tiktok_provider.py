"""Testa o leitor do provedor TikTok com uma ponte Node FALSA (só para teste; não é a live real)."""
import asyncio

from app.live import tiktok
from app.live.base import ChatMessage


async def test_provider_parses_bridge_events(tmp_path, monkeypatch):
    (tmp_path / "node_modules" / "tiktok-live-connector").mkdir(parents=True)
    (tmp_path / "bridge.mjs").write_text(
        'const o=x=>console.log(JSON.stringify(x));'
        'o({type:"state",state:"connecting",detail:"@x"});o({type:"state",state:"connected",detail:"sala 1"});'
        'o({type:"chat",id:"m1",userId:"u1",username:"Ana",text:"A1-A7"});'
        'o({type:"disconnected"});')
    monkeypatch.setattr(tiktok, "BRIDGE_DIR", tmp_path)
    got, states = [], []

    async def emit(m: ChatMessage):
        got.append(m)

    await tiktok.TikTokProvider().run("@x", emit, lambda s, d: states.append(s))
    assert states == ["connecting", "connected"]
    assert (got[0].platform, got[0].msg_id, got[0].username, got[0].text) == ("tiktok", "m1", "Ana", "A1-A7")


async def test_provider_raises_on_bridge_error(tmp_path, monkeypatch):
    (tmp_path / "node_modules" / "tiktok-live-connector").mkdir(parents=True)
    (tmp_path / "bridge.mjs").write_text('console.log(JSON.stringify({type:"error",message:"UserOfflineError: offline"}));process.exit(1)')
    monkeypatch.setattr(tiktok, "BRIDGE_DIR", tmp_path)
    try:
        await tiktok.TikTokProvider().run("@x", lambda m: asyncio.sleep(0), lambda s, d: None)
        raise AssertionError("deveria levantar")
    except RuntimeError as e:
        assert "UserOfflineError" in str(e)
