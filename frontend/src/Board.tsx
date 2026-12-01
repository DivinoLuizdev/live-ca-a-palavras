import { Fragment, useEffect, useRef, useState } from "react";
import type { Round } from "./types";

function colLabel(i: number) {
  let n = i + 1, s = "";
  while (n > 0) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = Math.floor((n - 1) / 26); }
  return s;
}

/** Tabuleiro: grade de letras + "cápsulas" coloridas que seguem exatamente o caminho de cada palavra. */
export function Board({ round, fontScale, gap }: { round: Round; fontScale: number; gap: number }) {
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 800, h: 800 });
  useEffect(() => {
    const el = box.current!;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    return () => ro.disconnect();
  }, []);

  const { rows, cols } = round;
  const cell = Math.max(10, Math.floor(Math.min((size.w - gap * cols) / (cols + 1), (size.h - gap * rows) / (rows + 1))));
  const pitch = cell + gap;
  const W = (cols + 1) * pitch - gap, H = (rows + 1) * pitch - gap;
  const cx = (c: number) => (c + 1) * pitch + cell / 2;
  const cy = (r: number) => (r + 1) * pitch + cell / 2;
  const font = Math.min(cell * 0.62 * fontScale, cell * 0.92);
  const hdr = Math.max(8, cell * 0.38);

  const capsule = (cells: [number, number][], color: string, key: string, opacity = 0.92, dashed = false) => {
    const a = cells[0], b = cells[cells.length - 1];
    return (
      <line key={key} x1={cx(a[1])} y1={cy(a[0])} x2={cx(b[1])} y2={cy(b[0])} stroke={color}
            strokeWidth={cell * 0.82} strokeLinecap="round" opacity={opacity}
            strokeDasharray={dashed ? `${cell * 0.25} ${cell * 0.2}` : undefined} />
    );
  };

  return (
    <div ref={box} className="flex h-full w-full items-center justify-center">
      <div className="relative rounded-xl p-3 shadow-2xl" style={{ background: "var(--paper)" }}>
        <div className="relative" style={{ width: W, height: H }}>
          <svg width={W} height={H} className="absolute left-0 top-0" aria-hidden>
            {round.missed.map((m, i) => capsule(m.cells, "#8d99ae", `m${i}`, 0.45))}
            {round.found.map((f) => capsule(f.cells, f.color, f.word))}
          </svg>
          <div className="relative grid" style={{ gridTemplateColumns: `repeat(${cols + 1}, ${cell}px)`, gap }}>
            <div />
            {Array.from({ length: cols }, (_, c) => (
              <div key={c} className="flex items-center justify-center font-bold text-slate-500"
                   style={{ height: cell, fontSize: hdr }}>{colLabel(c)}</div>
            ))}
            {round.grid.map((row, r) => (
              <Fragment key={r}>
                <div key={`h${r}`} className="flex items-center justify-center font-bold text-slate-500"
                     style={{ height: cell, fontSize: hdr }}>{r + 1}</div>
                {row.split("").map((ch, c) => (
                  <div key={`${r}-${c}`} className="letters flex items-center justify-center font-black"
                       style={{ height: cell, fontSize: font, lineHeight: 1,
                                boxShadow: "inset 0 0 0 1px var(--line)", borderRadius: 3 }}>{ch}</div>
                ))}
              </Fragment>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
