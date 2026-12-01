export interface FoundWord { word: string; cells: [number, number][]; color: string; user: string }
export interface Round {
  id: number; title: string; theme: string; rows: number; cols: number; grid: string[];
  total: number; found_count: number; remaining_count: number; participants: number; duration: number;
  status: "active" | "ended"; end_reason: "completed" | "timeout" | null;
  found: FoundWord[]; missed: { word: string; cells: [number, number][] }[];
}
export interface PublicState {
  server_time: number; phase: "empty" | "generating" | "playing" | "paused" | "intermission";
  settings: { font_scale: number; gap: number; title: string };
  round: Round | null; phase_ends_at: number | null; phase_remaining: number | null;
}
export interface Toast { id: number; word: string; user: string; color: string }
