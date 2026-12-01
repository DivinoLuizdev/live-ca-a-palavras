import { Board } from "./Board";
import { useGame, useTick } from "./useGame";

const fmt = (s: number) => {
  s = Math.max(0, Math.ceil(s));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};

function Counter({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-white/10 px-4 py-3">
      <div className="text-3xl font-black leading-none tabular-nums">{value}</div>
      <div className="mt-1 text-sm text-white/70">{label}</div>
    </div>
  );
}

export default function Game() {
  const { state, connected, toast, serverNow } = useGame();
  useTick();
  if (!state) return <div className="grid h-full place-items-center text-xl">Conectando ao servidor…</div>;

  const r = state.round;
  const left = state.phase_remaining ?? (state.phase_ends_at ? state.phase_ends_at - serverNow() : 0);
  const inter = state.phase === "intermission";
  const urgent = state.phase === "playing" && left < 60;

  let banner = "";
  if (state.phase === "paused") banner = "Jogo pausado";
  else if (state.phase === "generating") banner = "Gerando novo tabuleiro…";
  else if (inter && r) banner = (r.end_reason === "completed" ? "Todas as palavras foram encontradas! " : "Tempo esgotado. ") +
    `Próxima rodada em ${fmt(left)}`;

  return (
    <div className="flex h-full flex-col gap-3 p-3 lg:p-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-black leading-tight lg:text-4xl">{r?.title ?? state.settings.title}</h1>
          {r && <p className="text-lg text-white/75">Tema: <b className="text-white">{r.theme}</b> · rodada {r.id}</p>}
        </div>
        <div className={`rounded-xl px-5 py-2 text-center ${urgent ? "bg-red-600" : "bg-white/10"}`}>
          <div className="text-5xl font-black tabular-nums leading-none lg:text-6xl">{inter ? "--:--" : fmt(left)}</div>
          <div className="text-sm text-white/80">{state.phase === "paused" ? "pausado" : "tempo restante"}</div>
        </div>
      </header>

      {!connected && <div className="rounded bg-amber-500 px-3 py-1 font-bold text-black">Sem conexão — reconectando…</div>}
      {banner && <div className="rounded bg-sky-500 px-3 py-2 text-xl font-bold text-black">{banner}</div>}

      {r ? (
        <main className="flex min-h-0 flex-1 flex-col gap-3 lg:flex-row">
          <section className="min-h-[50vh] min-w-0 flex-1">
            <Board round={r} fontScale={state.settings.font_scale} gap={state.settings.gap} />
          </section>
          <aside className="flex w-full flex-col gap-3 lg:w-80">
            <div className="grid grid-cols-2 gap-2">
              <Counter label="palavras na rodada" value={r.total} />
              <Counter label="encontradas" value={r.found_count} />
              <Counter label="restantes" value={r.remaining_count} />
              <Counter label="participantes que acertaram" value={r.participants} />
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto rounded-lg bg-white/10 p-3">
              <h2 className="mb-2 font-bold">Palavras encontradas</h2>
              {r.found.length === 0 && <p className="text-white/60">Nenhuma ainda. Seja o primeiro!</p>}
              <ul className="flex flex-col gap-1.5">
                {[...r.found].reverse().map((f) => (
                  <li key={f.word} className="flex items-center gap-2">
                    <span className="h-4 w-4 shrink-0 rounded-full" style={{ background: f.color }} />
                    <span className="font-black tracking-wide">{f.word}</span>
                    <span className="truncate text-sm text-white/70">— {f.user}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg bg-amber-300 p-3 text-black">
              <h2 className="text-lg font-black leading-tight">Como participar</h2>
              <p className="mt-1 text-sm leading-snug">
                Ache uma palavra no quadro e envie no chat <b>somente as coordenadas</b> da primeira e da última letra. Não precisa escrever a palavra:
              </p>
              <p className="my-1 rounded bg-black px-2 py-1 text-center text-2xl font-black tracking-wider text-amber-300">A1-A7</p>
              <ul className="space-y-0.5 text-sm leading-snug">
                <li><b>Letra</b> = coluna (topo) · <b>número</b> = linha (lado)</li>
                <li>Exemplo: começa na coluna A, linha 1 e termina na coluna A, linha 7</li>
                <li>Vale na horizontal, vertical, diagonal e de trás pra frente</li>
                <li>Também aceito: <b>a1 a7</b> · <b>A1 até A7</b> · <b>A1:A7</b></li>
              </ul>
            </div>
          </aside>
        </main>
      ) : (
        <div className="grid flex-1 place-items-center text-xl">Preparando a primeira rodada…</div>
      )}

      {toast && (
        <div key={toast.id} className="pop fixed bottom-6 left-1/2 -translate-x-1/2 rounded-2xl px-6 py-3 text-2xl font-black text-black shadow-2xl"
             style={{ background: toast.color }}>
          {toast.user} achou {toast.word}!
        </div>
      )}
    </div>
  );
}
