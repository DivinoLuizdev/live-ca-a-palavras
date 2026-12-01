import { useCallback, useEffect, useRef, useState } from "react";
import type { PublicState, Toast } from "./types";

/** Conecta ao WebSocket, reconecta sozinho e mantém o relógio sincronizado com o servidor. */
export function useGame() {
  const [state, setState] = useState<PublicState | null>(null);
  const [connected, setConnected] = useState(false);
  const [toast, setToast] = useState<Toast | null>(null);
  const offset = useRef(0);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let timer: number | undefined;
    let closed = false;
    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.type === "state") {
          offset.current = m.data.server_time * 1000 - Date.now();
          setState(m.data);
        } else if (m.type === "found") {
          setToast({ id: Date.now(), ...m.data });
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) timer = window.setTimeout(connect, 1500);
      };
    };
    connect();
    return () => { closed = true; window.clearTimeout(timer); ws?.close(); };
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 6000);
    return () => window.clearTimeout(t);
  }, [toast]);

  const serverNow = useCallback(() => (Date.now() + offset.current) / 1000, []);
  return { state, connected, toast, serverNow };
}

export function useTick(ms = 250) {
  const [, set] = useState(0);
  useEffect(() => { const t = setInterval(() => set((n) => n + 1), ms); return () => clearInterval(t); }, [ms]);
}
