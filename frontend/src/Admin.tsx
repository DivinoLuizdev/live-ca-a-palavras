import { useCallback, useEffect, useState } from "react";

interface AdminState {
  settings: Record<string, any>;
  themes: Record<string, string>;
  state: { phase: string; round: any; phase_ends_at: number | null; phase_remaining: number | null; server_time: number };
  answers: { word: string; coords: string; found: boolean; user: string | null; color: string | null }[];
  players: { name: string; attempts: number; hits: number }[];
  history: { round_id: number; theme: string; total: number; found: number; reason: string }[];
  logs: { t: number; level: string; msg: string }[];
  live: { state: string; platform: string | null; target: string | null; detail: string | null; reconnects: number; comments: number; attempts: number };
  token_required: boolean;
}

const tokenKey = "lws_admin_token";

async function api(path: string, method = "GET", body?: unknown) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", "X-Admin-Token": localStorage.getItem(tokenKey) ?? "" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 401) throw new Error("401");
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail ?? `Erro ${res.status}`);
  return data;
}

const box = "rounded-lg bg-white/10 p-4";
const input = "w-full rounded bg-white px-2 py-1 text-black";
const btn = "rounded bg-sky-500 px-3 py-1.5 font-bold text-black hover:bg-sky-400 disabled:opacity-40";

export default function Admin() {
  const [s, setS] = useState<AdminState | null>(null);
  const [needToken, setNeedToken] = useState(false);
  const [msg, setMsg] = useState("");
  const [form, setForm] = useState<Record<string, any> | null>(null);
  const [live, setLive] = useState({ platform: "tiktok", target: "" });
  const [test, setTest] = useState({ username: "Teste admin", text: "" });

  const load = useCallback(async () => {
    try {
      const d: AdminState = await api("/api/admin/state");
      setS(d); setNeedToken(false);
      setForm((f) => f ?? { ...d.settings, duration_minutes: Math.round(d.settings.duration_seconds / 60) });
    } catch (e: any) { if (e.message === "401") setNeedToken(true); else setMsg(e.message); }
  }, []);
  useEffect(() => { load(); const t = setInterval(load, 2000); return () => clearInterval(t); }, [load]);

  const act = async (path: string, body?: unknown, ok = "Feito.") => {
    try { await api(path, "POST", body); setMsg(ok); load(); } catch (e: any) { setMsg(e.message); }
  };
  const save = (newRound: boolean) => {
    if (!form) return;
    const { duration_minutes, ...rest } = form;
    act("/api/admin/settings", { ...rest, duration_seconds: Math.round(Number(duration_minutes) * 60), new_round: newRound },
        newRound ? "Configurações salvas e nova rodada iniciada." : "Configurações salvas (valem na próxima rodada).");
  };
  const num = (k: string) => (
    <input className={input} type="number" step={k === "font_scale" ? 0.1 : 1} value={form?.[k] ?? ""}
           onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
  );

  if (needToken) {
    return (
      <div className="mx-auto max-w-sm p-8">
        <h1 className="mb-3 text-2xl font-black">Painel administrativo</h1>
        <p className="mb-2">Informe o token definido em ADMIN_TOKEN.</p>
        <input className={input} type="password" onKeyDown={(e) => {
          if (e.key === "Enter") { localStorage.setItem(tokenKey, (e.target as HTMLInputElement).value); load(); }
        }} placeholder="Token e Enter" />
      </div>
    );
  }
  if (!s || !form) return <div className="p-8">Carregando…</div>;

  const r = s.state.round;
  const liveColor = s.live.state === "connected" ? "bg-green-500" : s.live.state === "disconnected" ? "bg-slate-400" : "bg-amber-400";
  const running = s.state.phase !== "paused";

  return (
    <div className="mx-auto grid max-w-6xl gap-4 p-4 lg:grid-cols-2">
      <div className="flex items-center justify-between lg:col-span-2">
        <h1 className="text-3xl font-black">Painel administrativo</h1>
        <a className="underline" href="#/">Ver tela do jogo</a>
      </div>
      {msg && <div className="rounded bg-sky-500 px-3 py-2 font-bold text-black lg:col-span-2">{msg}</div>}

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Jogo</h2>
        <p className="mb-3">Estado: <b>{s.state.phase}</b>{r && <> · rodada {r.id} · {r.found_count}/{r.total} palavras</>}</p>
        <div className="flex flex-wrap gap-2">
          <button className={btn} disabled={running} onClick={() => act("/api/admin/start", undefined, "Jogo iniciado.")}>Iniciar</button>
          <button className={btn} disabled={!running} onClick={() => act("/api/admin/pause", undefined, "Jogo pausado.")}>Pausar</button>
          <button className={btn} onClick={() => act("/api/admin/new-round", undefined, "Nova rodada iniciada.")}>Nova rodada</button>
        </div>
      </section>

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Transmissão</h2>
        <p className="mb-2 flex items-center gap-2"><span className={`inline-block h-3 w-3 rounded-full ${liveColor}`} />
          <b>{s.live.state}</b> {s.live.target && `(${s.live.platform} ${s.live.target})`}</p>
        {s.live.detail && <p className="mb-2 text-sm text-amber-200">{s.live.detail}</p>}
        <p className="mb-2 text-sm text-white/70">Comentários recebidos: {s.live.comments} · tentativas com coordenadas: {s.live.attempts} · reconexões: {s.live.reconnects}</p>
        <div className="flex gap-2">
          <select className="rounded bg-white px-2 text-black" value={live.platform} onChange={(e) => setLive({ ...live, platform: e.target.value })}>
            <option value="tiktok">TikTok</option>
          </select>
          <input className={input} placeholder="@usuario da live" value={live.target} onChange={(e) => setLive({ ...live, target: e.target.value })} />
        </div>
        <div className="mt-2 flex gap-2">
          <button className={btn} onClick={() => act("/api/admin/live/connect", live, "Conectando…")}>Conectar</button>
          <button className={btn} onClick={() => act("/api/admin/live/disconnect", undefined, "Desconectado.")}>Desconectar</button>
        </div>
      </section>

      <section className={`${box} lg:col-span-2`}>
        <h2 className="mb-3 text-xl font-bold">Configurações</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <label>Linhas{num("rows")}</label>
          <label>Colunas{num("cols")}</label>
          <label>Palavras{num("word_count")}</label>
          <label>Duração (min){num("duration_minutes")}</label>
          <label>Tema
            <select className={input} value={form.theme} onChange={(e) => setForm({ ...form, theme: e.target.value })}>
              {Object.entries(s.themes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Tamanho das letras (×){num("font_scale")}</label>
          <label>Espaçamento (px){num("gap")}</label>
          <label>Intervalo entre rodadas (s){num("intermission_seconds")}</label>
          <label className="col-span-2">Título
            <input className={input} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
        </div>
        <div className="mt-3 flex gap-2">
          <button className={btn} onClick={() => save(false)}>Salvar</button>
          <button className={btn} onClick={() => save(true)}>Salvar e iniciar nova rodada</button>
        </div>
        <p className="mt-2 text-sm text-white/70">Tamanho do tabuleiro, palavras, tema e duração valem a partir da próxima rodada. Letras, espaçamento e título aplicam na hora.</p>
      </section>

      <section className={`${box} lg:col-span-2`}>
        <h2 className="mb-1 text-xl font-bold">Palavras e respostas esperadas desta rodada (só você vê)</h2>
        <p className="mb-2 text-sm text-white/70">Confira a palavra escondida, as coordenadas que o espectador deve enviar no chat e o estado atual de cada resposta.</p>
        <div className="max-h-80 overflow-auto">
          <table className="w-full min-w-[520px] text-left text-sm">
            <thead className="sticky top-0 bg-slate-800 text-white/70">
              <tr><th className="px-2 py-1">Palavra</th><th className="px-2 py-1">Coordenada esperada</th><th className="px-2 py-1">Estado atual</th></tr>
            </thead>
            <tbody>
          {s.answers.map((a) => (
            <tr key={a.word} className={a.found ? "bg-white/5 text-white/60" : ""}>
              <td className="px-2 py-1"><span className="mr-2 inline-block h-3 w-3 rounded-full align-middle" style={{ background: a.color ?? "transparent", border: a.color ? "none" : "1px solid #fff6" }} /><b className={a.found ? "line-through" : ""}>{a.word}</b></td>
              <td className="px-2 py-1 font-mono text-amber-300">{a.coords}</td>
              <td className="px-2 py-1">{a.found ? `Encontrada por ${a.user}` : "Aguardando resposta"}</td>
            </tr>
          ))}
          {!s.answers.length && <tr><td className="px-2 py-2 text-white/60" colSpan={3}>Sem rodada.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Palavras encontradas</h2>
        <ul className="max-h-56 overflow-y-auto">
          {r?.found.map((f: any) => (
            <li key={f.word} className="flex items-center gap-2"><span className="h-3 w-3 rounded-full" style={{ background: f.color }} /><b>{f.word}</b> — {f.user}</li>
          ))}
          {!r?.found.length && <li className="text-white/60">Nenhuma ainda.</li>}
        </ul>
      </section>

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Participantes da rodada</h2>
        <table className="w-full text-left text-sm"><thead><tr><th>Nome</th><th>Acertos</th><th>Tentativas</th></tr></thead>
          <tbody>{s.players.map((p) => <tr key={p.name}><td>{p.name}</td><td>{p.hits}</td><td>{p.attempts}</td></tr>)}</tbody></table>
        {!s.players.length && <p className="text-white/60">Ninguém tentou ainda.</p>}
      </section>

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Teste manual de tentativa</h2>
        <p className="mb-2 text-sm text-white/70">Simula uma resposta digitada pelo admin (registrada como teste manual, não como comentário da live).</p>
        <div className="flex gap-2">
          <input className={input} value={test.username} onChange={(e) => setTest({ ...test, username: e.target.value })} />
          <input className={input} placeholder="A1-A7" value={test.text} onChange={(e) => setTest({ ...test, text: e.target.value })} />
          <button className={btn} onClick={async () => {
            try { const d = await api("/api/admin/test-attempt", "POST", test); setMsg(`Resultado: ${d.status}${d.word ? " " + d.word : ""}${d.reason ? " (" + d.reason + ")" : ""}`); load(); }
            catch (e: any) { setMsg(e.message); }
          }}>Enviar</button>
        </div>
      </section>

      <section className={box}>
        <h2 className="mb-2 text-xl font-bold">Rodadas anteriores</h2>
        <ul className="text-sm">{s.history.map((h) => (
          <li key={h.round_id}>#{h.round_id} · {h.theme} · {h.found}/{h.total} · {h.reason === "completed" ? "completa" : "tempo esgotado"}</li>))}
        </ul>
      </section>

      <section className={`${box} lg:col-span-2`}>
        <h2 className="mb-2 text-xl font-bold">Logs</h2>
        <div className="max-h-64 overflow-y-auto font-mono text-xs">
          {[...s.logs].reverse().map((l, i) => (
            <div key={i} className={l.level === "ERROR" ? "text-red-300" : l.level === "WARNING" ? "text-amber-200" : ""}>
              {new Date(l.t * 1000).toLocaleTimeString()} [{l.level}] {l.msg}
            </div>))}
        </div>
      </section>
    </div>
  );
}
