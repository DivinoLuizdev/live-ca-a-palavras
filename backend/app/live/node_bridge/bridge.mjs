// Ponte TikTok Live: conecta com tiktok-live-connector e escreve eventos JSON (um por linha) no stdout.
// Uso: node bridge.mjs @usuario      Logs de diagnóstico vão para o stderr.
import { TikTokLiveConnection, WebcastEvent, ControlEvent } from "tiktok-live-connector";

const out = (o) => process.stdout.write(JSON.stringify(o) + "\n");
const uniqueId = (process.argv[2] || "").replace(/^@/, "").trim();
if (!uniqueId) { out({ type: "error", message: "usuário não informado" }); process.exit(2); }

const conn = new TikTokLiveConnection(uniqueId, {});
let finished = false;
const finish = (code) => { if (finished) return; finished = true; setTimeout(() => process.exit(code), 100); };

conn.on(WebcastEvent.CHAT, (d) => {
  const u = d.user || {};
  const text = d.content ?? d.comment ?? "";
  const uid = String(u.id ?? u.userId ?? u.displayId ?? u.uniqueId ?? "");
  const name = u.nickname || u.displayId || u.uniqueId || uid || "anônimo";
  const mid = String(d.common?.msgId ?? d.msgId ?? "") || `${uid}:${text}:${Math.floor(Date.now() / 1000)}`;
  out({ type: "chat", id: mid, userId: uid || name, username: name, text });
});
conn.on(ControlEvent.CONNECTED, (s) => out({ type: "state", state: "connected", detail: `sala ${s?.roomId ?? "?"}` }));
conn.on(ControlEvent.DISCONNECTED, () => { out({ type: "disconnected" }); finish(0); });
conn.on(ControlEvent.ERROR, (e) => process.stderr.write(`erro: ${e?.info ?? ""} ${e?.exception?.message ?? e}\n`));

// Se o processo pai (Python) morrer, o stdin fecha e a ponte encerra junto.
process.stdin.on("end", () => { conn.disconnect().catch(() => {}); finish(0); });
process.stdin.resume();
for (const sig of ["SIGTERM", "SIGINT"]) process.on(sig, () => { conn.disconnect().catch(() => {}); finish(0); });

out({ type: "state", state: "connecting", detail: `@${uniqueId}` });
conn.connect().catch((e) => {
  out({ type: "error", message: `${e?.name ?? "Error"}: ${e?.message ?? e}` });
  finish(1);
});
