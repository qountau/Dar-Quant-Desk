import React from "react";
import type { Bar, DataClass, InstrumentState, SessionState } from "./market";
import { SESSION_COLORS } from "./marketConsts";

export function DataBadge({ cls, label }: { cls: DataClass; label?: string }) {
  const kind =
    cls === "EXTERNAL_MARKET_DATA" ? "ext" :
    cls === "DERIVED_FROM_MARKET_DATA" ? "ext" :
    cls === "RECORDED_EVENT" ? "rec" :
    cls === "MODEL" || cls === "PAPER_SIMULATION" ? "model" :
    cls === "ASSUMPTION" ? "model" : "missing";
  return <span className={`dbadge ${kind}`}>{label ?? cls.replace(/_/g, " ")}</span>;
}

export function StateChip({ state }: { state: string }) {
  return <span className={`schip ${state}`}>{state}</span>;
}

export function Panel({
  title, children, style, glow, right,
}: {
  title: React.ReactNode; children: React.ReactNode;
  style?: React.CSSProperties; glow?: number; right?: React.ReactNode;
}) {
  const volSpeed = `${Math.max(2.2, 9 - (glow ?? 0.5) * 7)}s`;
  return (
    <div className="panel" style={{ ...style, ["--vol-speed" as string]: volSpeed }}>
      <div className="glow" />
      <h3><span>{title}</span>{right}</h3>
      {children}
    </div>
  );
}

export function Stat({ k, v, s, cls }: { k: string; v: React.ReactNode; s?: React.ReactNode; cls?: string }) {
  return (
    <div className="stat">
      <div className="k">{k}</div>
      <div className={`v ${cls ?? ""}`}>{v}</div>
      {s ? <div className="s">{s}</div> : null}
    </div>
  );
}

export function Meter({ value }: { value: number }) {
  return (
    <div className="meter">
      <i style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </div>
  );
}

export function KV({ k, v, cls }: { k: React.ReactNode; v: React.ReactNode; cls?: string }) {
  return (
    <div className="kv">
      <span className="k">{k}</span>
      <span className={`v ${cls ?? ""}`}>{v}</span>
    </div>
  );
}

/** True EMA series over displayed bars (real computation, no smoothing tricks). */
function emaPath(bars: Bar[], period: number): number[] {
  const k = 2 / (period + 1);
  const out: number[] = [];
  let e = bars[0]?.c ?? 0;
  for (let i = 0; i < bars.length; i++) {
    e = i === 0 ? bars[i].c : bars[i].c * k + e * (1 - k);
    out.push(e);
  }
  return out;
}

/** Candlestick chart from REAL bars (SVG). Animates via playback slices. */
export function CandleChart({
  bars, height = 220, ema20, ema50, animate = true,
}: {
  bars: Bar[]; height?: number; ema20?: number; ema50?: number; animate?: boolean;
}) {
  const data = bars.slice(-90);
  if (data.length < 5) return <div className="chart-wrap" style={{ height }}>WAITING_FOR_DATA</div>;
  const W = 720, H = height, pad = 8;
  const lo = Math.min(...data.map((b) => b.l));
  const hi = Math.max(...data.map((b) => b.h));
  const span = hi - lo || 1;
  const x = (i: number) => pad + (i * (W - pad * 2)) / data.length;
  const y = (p: number) => H - pad - ((p - lo) / span) * (H - pad * 2);
  const cw = Math.max(1.2, (W - pad * 2) / data.length - 1.2);
  const last = data[data.length - 1].c;
  return (
    <div className="chart-wrap">
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} style={{ height }}>
        {[0.25, 0.5, 0.75].map((f) => (
          <line key={f} className="grid-line" x1={0} x2={W} y1={H * f} y2={H * f} />
        ))}
        {data.map((b, i) => {
          const up = b.c >= b.o;
          const top = y(Math.max(b.o, b.c));
          const bot = y(Math.min(b.o, b.c));
          return (
            <g key={i}>
              <line x1={x(i)} x2={x(i)} y1={y(b.h)} y2={y(b.l)} stroke={up ? "var(--good)" : "var(--bad)"} strokeWidth={0.7} />
              <rect
                x={x(i) - cw / 2} y={top} width={cw} height={Math.max(1, bot - top)}
                className={up ? "candle-up" : "candle-down"}
                opacity={animate ? 0.5 + (i / data.length) * 0.5 : 1}
              />
            </g>
          );
        })}
        <line className="last-line" x1={0} x2={W} y1={y(last)} y2={y(last)} />
        {ema20 !== undefined && (
          <polyline className="ema-line" points={emaPath(data, 20).map((p, i) => `${x(i)},${y(p)}`).join(" ")} />
        )}
        {ema50 !== undefined && (
          <polyline className="ema-line slow" points={emaPath(data, 50).map((p, i) => `${x(i)},${y(p)}`).join(" ")} />
        )}
      </svg>
    </div>
  );
}

/** Session ring — real FX sessions in EAT, driven by the live clock. */
export function SessionRing({ session }: { session: SessionState }) {
  const eatH = parseInt(session.nowEAT.slice(0, 2), 10) + parseInt(session.nowEAT.slice(3, 5), 10) / 60;
  return (
    <div className="session-ring">
      <svg viewBox="0 0 100 100">
        {SESSION_COLORS.map((s) => {
          const startA = (s.startH / 24) * 360;
          const endA = (Math.min(s.endH, 24) / 24) * 360;
          const r = 38;
          const circ = 2 * Math.PI * r;
          const frac = (endA - startA) / 360;
          const active = session.active.includes(s.name as never);
          return (
            <circle
              key={s.name} cx="50" cy="50" r={r} fill="none"
              stroke={active ? s.color : "var(--border)"}
              strokeWidth={active ? 7 : 4}
              strokeDasharray={`${circ * frac} ${circ}`}
              strokeDashoffset={-(startA / 360) * circ}
              opacity={active ? 0.95 : 0.35}
              style={{ transition: "all .6s" }}
            />
          );
        })}
        <circle cx="50" cy="50" r="2.2" fill="var(--accent)"
          style={{ transform: `rotate(${(eatH / 24) * 360}deg)`, transformOrigin: "50px 50px", transition: "transform .8s" }} />
      </svg>
      <div className="label">
        <div className="clock">{session.nowEAT}</div>
        <div style={{ fontSize: 9, color: "var(--muted)", letterSpacing: 1 }}>EAT · UTC+3</div>
        <div style={{ marginTop: 5, fontSize: 9.5, maxWidth: 120, color: "var(--accent)" }}>
          {session.active.length ? session.active.join(" + ") : "OFF-SESSION"}
        </div>
      </div>
    </div>
  );
}

/** Ticker driven by REAL prices; scroll speed scales with real volatility. */
export function Ticker({ instruments }: { instruments: Record<string, InstrumentState> }) {
  const items = Object.values(instruments).filter((i) => i.last > 0);
  if (!items.length) return null;
  const avgVol = items.reduce((a, b) => a + b.atrPercentile, 0) / items.length;
  const speed = `${Math.max(8, 34 - avgVol * 24)}s`;
  const row = items.map((i) => (
    <span className="ticker-item" key={i.name}>
      <span className="sym">{i.name}</span>
      <span>{i.name === "USDJPY" ? i.last.toFixed(2) : i.last.toFixed(i.name === "XAUUSD" ? 2 : 5)}</span>
      <span className={i.changePct >= 0 ? "up" : "down"}>
        {i.changePct >= 0 ? "▲" : "▼"} {Math.abs(i.changePct).toFixed(3)}%
      </span>
    </span>
  ));
  return (
    <div className="ticker">
      <div className="ticker-track" style={{ ["--ticker-speed" as string]: speed }}>
        {row}{row}
      </div>
    </div>
  );
}
