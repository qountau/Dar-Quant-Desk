import { loadCandlesMap } from "./lib/api";
/**
 * REAL MARKET ENGINE — drives every animation in the prototypes.
 *
 * Data classes (labelled in the UI on every figure):
 *   EXTERNAL_MARKET_DATA  — real candles from Yahoo Finance (build-time snapshot
 *                           + optional live fetch from the browser).
 *   MISSING               — when a source is unavailable; the UI must show it.
 *
 * Nothing here fabricates prices. Derived values (ATR, RSI, regime) are
 * computed from the real bars and labelled DERIVED_FROM_MARKET_DATA.
 */
import { create } from "zustand";

export type DataClass =
  | "EXTERNAL_MARKET_DATA"
  | "DERIVED_FROM_MARKET_DATA"
  | "RECORDED_EVENT"
  | "MODEL"
  | "PAPER_SIMULATION"
  | "ASSUMPTION"
  | "MISSING";

export interface Bar { t: number; o: number; h: number; l: number; c: number }
export type Quote = { t: number; o: number; h: number; l: number; c: number };

export interface InstrumentState {
  name: string;
  bars: Bar[];           // real M5 bars
  h1: Bar[];             // real H1 bars
  last: number;
  prev: number;
  changePct: number;
  atr: number;           // ATR(14) on M5, derived
  atrPercentile: number; // 0..1 vs own recent history, derived
  rsi: number;           // RSI(14) on M5, derived
  ema20: number;
  ema50: number;
  regime: "TREND_UP" | "TREND_DOWN" | "RANGE" | "EXPANSION";
  dataClass: DataClass;
  liveBound: boolean;
}

export type SessionName = "SYDNEY" | "TOKYO" | "LONDON" | "NEW_YORK";

/** FX sessions in Africa/Dar_es_Salaam (EAT, UTC+3) — real market structure. */
const SESSIONS_EAT: { name: SessionName; startH: number; endH: number; color: string }[] = [
  { name: "SYDNEY", startH: 1, endH: 10, color: "#38bdf8" },
  { name: "TOKYO", startH: 3, endH: 12, color: "#a78bfa" },
  { name: "LONDON", startH: 11, endH: 20, color: "#34d399" },
  { name: "NEW_YORK", startH: 16, endH: 24 + 1, color: "#fbbf24" },
];

export interface SessionState {
  nowEAT: string;
  dayEAT: string;
  active: SessionName[];
  nextOpenMin: number;
  liquidityScore: number; // 0..1 from real session overlap structure
}

export function computeSessions(date = new Date()): SessionState {
  // EAT = UTC+3
  const eat = new Date(date.getTime() + 3 * 3600e3);
  const h = eat.getUTCHours() + eat.getUTCMinutes() / 60;
  const active: SessionName[] = [];
  for (const s of SESSIONS_EAT) {
    const end = s.endH > 24 ? s.endH - 24 : s.endH;
    const inS =
      s.endH > 24 ? h >= s.startH || h < end : h >= s.startH && h < s.endH;
    if (inS) active.push(s.name);
  }
  let liquidityScore = active.length / 4;
  if (active.includes("LONDON") && active.includes("NEW_YORK")) liquidityScore = 1;
  else if (active.includes("LONDON") || active.includes("NEW_YORK")) liquidityScore = Math.max(liquidityScore, 0.7);
  const pad = (n: number) => String(n).padStart(2, "0");
  return {
    nowEAT: `${pad(eat.getUTCHours())}:${pad(eat.getUTCMinutes())}:${pad(eat.getUTCSeconds())}`,
    dayEAT: eat.toISOString().slice(0, 10),
    active,
    nextOpenMin: 0,
    liquidityScore,
  };
}

// ------------------------------------------------------------- indicators ---

export function ema(values: number[], period: number): number {
  if (!values.length) return 0;
  const k = 2 / (period + 1);
  let e = values[0];
  for (let i = 1; i < values.length; i++) e = values[i] * k + e * (1 - k);
  return e;
}

export function atrSeries(bars: Bar[], period = 14): number[] {
  const out: number[] = [];
  for (let i = 1; i < bars.length; i++) {
    const tr = Math.max(
      bars[i].h - bars[i].l,
      Math.abs(bars[i].h - bars[i - 1].c),
      Math.abs(bars[i].l - bars[i - 1].c),
    );
    out.push(tr);
    if (out.length > period * 4) out.shift();
  }
  return out;
}

export function atr(bars: Bar[], period = 14): number {
  const s = atrSeries(bars, period);
  if (!s.length) return 0;
  return s.slice(-period).reduce((a, b) => a + b, 0) / Math.min(period, s.length);
}

export function atrPercentile(bars: Bar[]): number {
  const s = atrSeries(bars);
  if (s.length < 20) return 0.5;
  const cur = atr(bars);
  const below = s.filter((v) => v <= cur).length;
  return below / s.length;
}

export function rsi(bars: Bar[], period = 14): number {
  if (bars.length < period + 1) return 50;
  let gain = 0, loss = 0;
  for (let i = bars.length - period; i < bars.length; i++) {
    const d = bars[i].c - bars[i - 1].c;
    if (d >= 0) gain += d; else loss -= d;
  }
  if (loss === 0) return 100;
  const rs = gain / loss;
  return 100 - 100 / (1 + rs);
}

export function classifyRegime(bars: Bar[]): InstrumentState["regime"] {
  if (bars.length < 60) return "RANGE";
  const closes = bars.map((b) => b.c);
  const e20 = ema(closes.slice(-120), 20);
  const e50 = ema(closes.slice(-120), 50);
  const slope = (e20 - e50) / e50;
  const ap = atrPercentile(bars);
  if (ap > 0.8) return "EXPANSION";
  if (slope > 0.0004) return "TREND_UP";
  if (slope < -0.0004) return "TREND_DOWN";
  return "RANGE";
}

// ------------------------------------------------------------------ store ---

interface MarketStore {
  ready: boolean;
  provenance: string;
  retrievedUTC: string;
  liveBound: boolean;
  liveStatus: "BUILD_SNAPSHOT" | "LIVE_FETCH_OK" | "LIVE_FETCH_FAILED_WAITING_FOR_DATA";
  instruments: Record<string, InstrumentState>;
  session: SessionState;
  playbackIndex: number;
  motionOn: boolean;
  tick: () => void;
  setMotion: (on: boolean) => void;
  tryLiveRefresh: () => Promise<void>;
}

const NAMES = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "XAUUSD"];

function buildInstrument(name: string, m5: Bar[], h1: Bar[]): InstrumentState {
  const bars = m5.length ? m5 : h1;
  const closes = bars.map((b) => b.c);
  const last = closes[closes.length - 1] ?? 0;
  const prev = closes[closes.length - 2] ?? last;
  return {
    name,
    bars: m5,
    h1,
    last,
    prev,
    changePct: prev ? ((last - prev) / prev) * 100 : 0,
    atr: atr(bars),
    atrPercentile: atrPercentile(bars),
    rsi: rsi(bars),
    ema20: ema(closes.slice(-200), 20),
    ema50: ema(closes.slice(-200), 50),
    regime: classifyRegime(bars),
    dataClass: bars.length ? "EXTERNAL_MARKET_DATA" : "MISSING",
    liveBound: false,
  };
}

export const useMarket = create<MarketStore>((set, get) => ({
  ready: false,
  provenance: "",
  retrievedUTC: "",
  liveBound: false,
  liveStatus: "BUILD_SNAPSHOT",
  instruments: {},
  session: computeSessions(),
  playbackIndex: 0,
  motionOn: true,

  setMotion: (on) => set({ motionOn: on }),

  tick: () => {
    const st = get();
    if (!st.ready) return;
    const instruments = { ...st.instruments };
    // playback cursor sweeps the real bars so charts animate real price action
    const idx = (st.playbackIndex + 2) % 400;
    for (const [name, inst] of Object.entries(instruments)) {
      const n = inst.bars.length;
      if (!n) continue;
      const slice = inst.bars.slice(Math.max(0, n - 240 - idx), n - idx || undefined);
      if (slice.length < 30) continue;
      const closes = slice.map((b) => b.c);
      instruments[name] = {
        ...inst,
        last: closes[closes.length - 1],
        prev: closes[closes.length - 2],
        changePct: ((closes[closes.length - 1] - closes[closes.length - 2]) / closes[closes.length - 2]) * 100,
        atr: atr(slice),
        atrPercentile: atrPercentile(slice),
        rsi: rsi(slice),
        ema20: ema(closes.slice(-200), 20),
        ema50: ema(closes.slice(-200), 50),
        regime: classifyRegime(slice),
      };
    }
    set({ instruments, session: computeSessions(), playbackIndex: idx });
  },

  tryLiveRefresh: async () => {
    // Browser-side live bind to the same public source (EXTERNAL_MARKET_DATA).
    // On failure the UI must show WAITING_FOR_DATA — never fake ticks.
    try {
      const res = await fetch(
        "/yahoo-api/v8/finance/chart/EURUSD=X?interval=5m&range=1d",
        { signal: AbortSignal.timeout(8000) },
      );
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      const r = data?.chart?.result?.[0];
      const ts: number[] | undefined = r?.timestamp;
      const q = r?.indicators?.quote?.[0];
      if (!ts?.length || !q) throw new Error("empty");
      const bars: Bar[] = [];
      for (let i = 0; i < ts.length; i++) {
        const [o, h, l, c] = [q.open[i], q.high[i], q.low[i], q.close[i]];
        if (o == null || h == null || l == null || c == null) continue;
        bars.push({ t: ts[i] * 1000, o, h, l, c });
      }
      const st = get();
      const inst = { ...st.instruments["EURUSD"], bars, last: bars[bars.length - 1].c, liveBound: true, dataClass: "EXTERNAL_MARKET_DATA" as DataClass };
      inst.changePct = ((inst.last - bars[bars.length - 2].c) / bars[bars.length - 2].c) * 100;
      inst.atr = atr(bars); inst.atrPercentile = atrPercentile(bars);
      inst.rsi = rsi(bars); inst.regime = classifyRegime(bars);
      set({
        instruments: { ...st.instruments, EURUSD: inst },
        liveBound: true,
        liveStatus: "LIVE_FETCH_OK",
      });
    } catch {
      set({ liveStatus: "LIVE_FETCH_FAILED_WAITING_FOR_DATA" });
    }
  },
}));

export async function loadMarketData(): Promise<void> {
  // LIVE engine bars via authenticated API (static /data/real_candles.json retired)
  const { map: raw, __error } = await loadCandlesMap(
    NAMES.flatMap((n) => [`${n}_M5`, `${n}_H1`]), 500);
  const prov: { data_class: string; error: string | null; source: string; retrieved_utc: string } = {
    data_class: __error ? "API_ERROR" : "LIVE_ENGINE_BARS",
    error: __error ?? null,
    source: "/api/agents/market/bars",
    retrieved_utc: new Date().toISOString(),
  };
  const instruments: Record<string, InstrumentState> = {};
  for (const name of NAMES) {
    const m5: Bar[] = (raw[`${name}_M5`] ?? []).map((b: number[]) => ({ t: b[0] * 1000, o: b[1], h: b[2], l: b[3], c: b[4] }));
    const h1: Bar[] = (raw[`${name}_H1`] ?? []).map((b: number[]) => ({ t: b[0] * 1000, o: b[1], h: b[2], l: b[3], c: b[4] }));
    instruments[name] = buildInstrument(name, m5, h1);
  }
  useMarket.setState({
    ready: true,
    instruments,
    provenance: prov.source ?? "unknown",
    retrievedUTC: prov.retrieved_utc ?? "",
  });
  void useMarket.getState().tryLiveRefresh();
}
