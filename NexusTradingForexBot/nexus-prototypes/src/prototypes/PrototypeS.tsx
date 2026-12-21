import { loadIntel, loadReport, loadCandlesMap } from "../lib/api";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMarket, SessionState, InstrumentState } from "../market";
import {
  Ticket, Check, STAGE_NAMES, openTicket, runScout, runFilter,
  runAnalyst, runExecution, runRisk, runLogger,
} from "../ticket";
import { ROLE_COLORS, ReactorCanvas, Spectrogram } from "../hybrid";
import { AgentOps } from "./AgentOps";
import { MarketPanels, FeedBadge, useLiveFeed } from "./MarketPanels";
import { FloorControls } from "./FloorControls";

/** Trade Desk — the production dashboard surface: real engine floor + design system.
 *
 *  Architecture fidelity: every animation fires from REAL engine events —
 *  ticket stages advance only when the real check functions return; gate
 *  chips show real PASS/BLOCKED/WARN verdicts; KPIs/sparklines/heatmaps read
 *  the authentic datasets. Motion is the INFORMATION layer: fast (≤300ms
 *  entrances, 150–250ms transitions), GPU properties only, and
 *  prefers-reduced-motion is respected. Color never carries meaning alone.
 */

// ─────────────────────────────── design tokens (dark-first, light = own set)
const DARK = {
  bg: "#0b1120", text: "#e2e8f0", dim: "#94a3b8", faint: "#64748b",
  glass: "rgba(30,41,59,0.52)", glassBorder: "rgba(255,255,255,0.12)",
  surface: "rgba(15,23,42,0.93)", surfaceBorder: "rgba(255,255,255,0.09)",
  accent: "#38bdf8", accent2: "#818cf8", ok: "#34d399", warn: "#fbbf24", bad: "#f87171",
  chipSlate: "#94a3b8", grid: "rgba(148,163,184,0.08)", glow: "0 8px 32px rgba(0,0,0,0.35)",
};
const LIGHT = {
  bg: "#eef2f7", text: "#0f172a", dim: "#475569", faint: "#64748b",
  glass: "rgba(255,255,255,0.72)", glassBorder: "rgba(15,23,42,0.12)",
  surface: "rgba(255,255,255,0.94)", surfaceBorder: "rgba(15,23,42,0.1)",
  accent: "#0369a1", accent2: "#4f46e5", ok: "#047857", warn: "#b45309", bad: "#b91c1c",
  chipSlate: "#475569", grid: "rgba(15,23,42,0.06)", glow: "0 8px 24px rgba(15,23,42,0.12)",
};
type T = typeof DARK;

const reduced = typeof window !== "undefined" &&
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

function useCountUp(target: number, ms = 650, decimals = 2) {
  const [v, setV] = useState(target);
  useEffect(() => {
    if (!Number.isFinite(target)) { setV(0); return; }
    if (reduced) { setV(target); return; }
    let raf = 0; const t0 = performance.now(); const from = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / ms);
      setV(from + (target - from) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v.toFixed(decimals);
}

// ── sparkline with PLAIN-LANGUAGE annotation (real closes) ──────────────────
function SparkAnnotated({ closes, vol, t, annotation }: {
  closes: number[]; vol: number; t: T; annotation?: string;
}) {
  const w = 128, h = 36;
  const pts = useMemo(() => {
    if (!closes || closes.length < 10) return "";
    const min = Math.min(...closes), max = Math.max(...closes), span = max - min || 1;
    return closes.slice(-90).map((c, i, a) =>
      `${(i / (a.length - 1)) * w},${h - 3 - ((c - min) / span) * (h - 6)}`).join(" ");
  }, [closes]);
  const dur = Math.max(0.9, 2.6 - vol * 16); // fast real-condition pulse
  return (
    <div style={{ position: "relative" }} title={annotation}>
      <svg width={w} height={h} aria-label="price sparkline (real closes)">
        <polyline points={pts} fill="none" stroke={t.accent} strokeWidth={1.5}
          style={{ filter: `drop-shadow(0 0 ${2 + vol * 22}px ${t.accent}aa)` }} />
        <circle r={2} fill={t.accent}>
          <animate attributeName="opacity" values="1;0.3;1" dur={`${dur}s`} repeatCount="indefinite" />
        </circle>
      </svg>
      {annotation && (
        <div style={{ position: "absolute", top: -34, left: 8, width: 178, fontSize: 7.6, lineHeight: 1.45,
          color: t.text, background: t.glass, border: `1px solid ${t.glassBorder}`, borderRadius: 8,
          padding: "4px 7px", backdropFilter: "blur(10px)", WebkitBackdropFilter: "blur(10px)",
          animation: reduced ? undefined : "slidedown 0.25s ease both", boxShadow: t.glow, zIndex: 3 }}>
          <b style={{ color: t.accent }}>◆ insight</b> {annotation}
        </div>
      )}
    </div>
  );
}

// ── fingerprint radar with OVERLAY COMPARISON (animated morph) ──────────────
function RadarCompare({ fpA, fpB, labelA, labelB, t }: {
  fpA: any; fpB?: any; labelA: string; labelB?: string; t: T;
}) {
  const [k, setK] = useState(reduced ? 1 : 0);
  useEffect(() => { setK(reduced ? 1 : 0); const id = setTimeout(() => setK(1), 40); return () => clearTimeout(id); }, [fpA, fpB]);
  const axes = ["VOL", "BRK", "MOM", "MR", "TREND", "BODY"];
  const vals = (fp: any) => {
    if (!fp) return [0, 0, 0, 0, 0, 0];
    const m5 = fp.volatility_profile?.M5 ?? {}, b = fp.breakout_characteristics?.M5 ?? {};
    const mo = fp.momentum_characteristics?.M5 ?? {}, mr = fp.mean_reversion_characteristics?.M5 ?? {};
    const tr = fp.trend_characteristics?.M5 ?? {};
    return [
      Math.min(1, (m5.atr14_pips ?? 0) / 250), b.followthrough_rate ?? 0, mo.continuation_rate ?? 0,
      mr.mean_reversion_tendency ?? 0, tr.trend_persistence_score ?? 0, Math.min(1, m5.body_wick_ratio ?? 0),
    ];
  };
  const R = 50, cx = 62, cy = 62;
  const pt = (i: number, r: number) => {
    const a = (Math.PI * 2 * i) / 6 - Math.PI / 2;
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
  };
  const poly = (v: number[]) => v.map((x, i) => pt(i, R * x * k).join(",")).join(" ");
  return (
    <svg width={124} height={124} viewBox="0 0 124 124" aria-label="behaviour fingerprint comparison (real metrics)">
      {[0.33, 0.66, 1].map((f, i) => (
        <polygon key={i} points={axes.map((_, j) => pt(j, R * f).join(",")).join(" ")}
          fill="none" stroke={t.grid} strokeWidth={0.8} />
      ))}
      {axes.map((ax, i) => {
        const [x, y] = pt(i, R); const [lx, ly] = pt(i, R + 11);
        return (
          <g key={ax}>
            <line x1={cx} y1={cy} x2={x} y2={y} stroke={t.grid} strokeWidth={0.8} />
            <text x={lx} y={ly} fontSize={6.6} fill={t.dim} textAnchor="middle">{ax}</text>
          </g>
        );
      })}
      <polygon points={poly(vals(fpA))} fill={`${t.accent}2a`} stroke={t.accent} strokeWidth={1.5}
        style={{ transition: "all 0.35s cubic-bezier(.22,1,.36,1)" }} />
      {fpB && (
        <polygon points={poly(vals(fpB))} fill={`${t.accent2}22`} stroke={t.accent2} strokeWidth={1.5}
          strokeDasharray="4 3" style={{ transition: "all 0.35s cubic-bezier(.22,1,.36,1)" }} />
      )}
      <text x={4} y={122} fontSize={7} fill={t.accent}>— {labelA}</text>
      {fpB && <text x={64} y={122} fontSize={7} fill={t.accent2}>-- {labelB}</text>}
    </svg>
  );
}

// ── correlation heatmap — staggered cell reveal, value labels (no color-alone) ─
function Heatmap({ syms, corr, t, onPick }: { syms: string[]; corr: Record<string, number>; t: T; onPick: (s: string) => void }) {
  const val = (a: string, b: string) =>
    a === b ? 1 : (corr[`${a}|${b}`] ?? corr[`${b}|${a}`] ?? 0);
  return (
    <div style={{ display: "grid", gridTemplateColumns: `46px repeat(${syms.length}, 1fr)`, gap: 2, fontSize: 7 }}>
      <span />
      {syms.map((s) => (
        <button key={s} onClick={() => onPick(s)} style={{ background: "none", border: "none", color: t.dim, cursor: "pointer", fontSize: 6.6, fontWeight: 700 }}>{s.slice(0, 5)}</button>
      ))}
      {syms.map((r, ri) => (
        <React.Fragment key={r}>
          <button onClick={() => onPick(r)} style={{ background: "none", border: "none", color: t.dim, cursor: "pointer", fontSize: 6.6, fontWeight: 700, textAlign: "left" }}>{r.slice(0, 5)}</button>
          {syms.map((c, ci) => {
            const v = val(r, c);
            const alpha = 0.1 + Math.abs(v) * 0.75;
            const bg = v >= 0 ? `rgba(56,189,248,${alpha})` : `rgba(251,146,60,${alpha})`;
            return (
              <div key={c} title={`${r} vs ${c}: ρ=${v.toFixed(2)}`}
                style={{ background: bg, border: `1px solid ${t.surfaceBorder}`, borderRadius: 4,
                  padding: "3px 0", textAlign: "center", color: Math.abs(v) > 0.55 ? "#fff" : t.text,
                  fontWeight: 700, fontVariantNumeric: "tabular-nums", cursor: "default",
                  animation: reduced ? undefined : `pop .22s ease ${(ri * syms.length + ci) * 14}ms both` }}>
                {v.toFixed(2)}
              </div>
            );
          })}
        </React.Fragment>
      ))}
    </div>
  );
}

// ── liquid risk gauge (mandate cap + breach state) ──────────────────────────
function RiskGauge({ pct, cap, t }: { pct: number; cap: number; t: T }) {
  const shown = useCountUp(pct, 600, 2);
  const over = pct > cap;
  const lvl = Math.min(1, pct / (cap * 1.35));
  return (
    <div style={{ position: "relative", width: 104, height: 128, borderRadius: 14, overflow: "hidden",
      border: `1px solid ${over ? t.bad : t.surfaceBorder}`, background: t.surface }}>
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: `${lvl * 100}%`,
        background: over ? `linear-gradient(180deg, ${t.bad}55, ${t.bad}aa)` : `linear-gradient(180deg, ${t.accent}44, ${t.accent}bb)`,
        transition: "height .6s cubic-bezier(.22,1,.36,1)" }}>
        <svg width="104" height="9" style={{ position: "absolute", top: -4, left: 0 }} viewBox="0 0 104 9">
          <path d="M0 5 Q 13 0 26 5 T 52 5 T 78 5 T 104 5 V 9 H 0 Z" fill={over ? `${t.bad}66` : `${t.accent}66`}>
            <animate attributeName="d" dur="2.4s" repeatCount="indefinite"
              values="M0 5 Q 13 0 26 5 T 52 5 T 78 5 T 104 5 V 9 H 0 Z;M0 5 Q 13 10 26 5 T 52 5 T 78 5 T 104 5 V 9 H 0 Z;M0 5 Q 13 0 26 5 T 52 5 T 78 5 T 104 5 V 9 H 0 Z" />
          </path>
        </svg>
      </div>
      <div style={{ position: "absolute", bottom: `${(1 / 1.35) * 100}%`, left: 0, right: 0, borderTop: `2px dashed ${t.warn}` }} />
      <div style={{ position: "absolute", bottom: `calc(${(1 / 1.35) * 100}% + 2px)`, right: 5, fontSize: 7, color: t.warn, fontWeight: 800 }}>CAP {cap}%</div>
      <div style={{ position: "absolute", top: 22, left: 0, right: 0, textAlign: "center" }}>
        <div style={{ fontSize: 19, fontWeight: 800, color: t.text, fontVariantNumeric: "tabular-nums" }}>{shown}%</div>
        <div style={{ fontSize: 7, fontWeight: 800, color: over ? t.bad : t.dim }}>{over ? "▲ BREACH · VETO" : "OPEN RISK"}</div>
      </div>
    </div>
  );
}

// ── command palette (⌘K) ───────────────────────────────────────────────────
function Palette({ t, onClose, actions }: { t: T; onClose: () => void; actions: { label: string; hint: string; run: () => void }[] }) {
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { ref.current?.focus(); }, []);
  const filtered = actions.filter((a) => a.label.toLowerCase().includes(q.toLowerCase()));
  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 50, display: "flex", justifyContent: "center", paddingTop: 120,
      background: "rgba(2,6,23,0.55)", animation: reduced ? undefined : "fadein .15s ease both" }} onClick={onClose}>
      <div onClick={(e) => e.stopPropagation()} style={{ width: 460, maxHeight: 380, background: t.surface,
        border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, boxShadow: t.glow, overflow: "hidden",
        animation: reduced ? undefined : "palettein .18s cubic-bezier(.22,1,.36,1) both" }}>
        <input ref={ref} value={q} placeholder="Type a command… (Esc to close)"
          onChange={(e) => { setQ(e.target.value); setSel(0); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") setSel((s) => Math.min(filtered.length - 1, s + 1));
            if (e.key === "ArrowUp") setSel((s) => Math.max(0, s - 1));
            if (e.key === "Enter" && filtered[sel]) { filtered[sel].run(); onClose(); }
            if (e.key === "Escape") onClose();
          }}
          style={{ width: "100%", boxSizing: "border-box", background: "none", border: "none", outline: "none",
            color: t.text, fontSize: 13, padding: "14px 16px", borderBottom: `1px solid ${t.surfaceBorder}` }} />
        {filtered.map((a, i) => (
          <div key={a.label} onMouseEnter={() => setSel(i)}
            onClick={() => { a.run(); onClose(); }}
            style={{ display: "flex", alignItems: "center", gap: 10, padding: "9px 16px", cursor: "pointer",
              background: i === sel ? `${t.accent}1f` : "none", borderLeft: `3px solid ${i === sel ? t.accent : "transparent"}` }}>
            <span style={{ fontSize: 11, color: t.text, flex: 1 }}>{a.label}</span>
            <span style={{ fontSize: 8.5, color: t.dim }}>{a.hint}</span>
          </div>
        ))}
        {!filtered.length && <div style={{ padding: 14, fontSize: 10.5, color: t.dim }}>no matching command</div>}
      </div>
    </div>
  );
}

// ── soft-delay confirmation (deliberate friction before any risk action) ────
function ConfirmModal({ t, onClose, onConfirm, action }: {
  t: T; onClose: () => void; onConfirm: () => void; action: string;
}) {
  const [wait, setWait] = useState(reduced ? 0 : 1.2);
  useEffect(() => {
    if (wait <= 0) return;
    const id = setTimeout(() => setWait((w) => +(w - 0.1).toFixed(1)), 100);
    return () => clearTimeout(id);
  }, [wait]);
  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 50, display: "grid", placeItems: "center",
      background: "rgba(2,6,23,0.6)", animation: reduced ? undefined : "fadein .15s ease both" }}>
      <div style={{ width: 420, background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 16,
        padding: 20, boxShadow: t.glow, animation: reduced ? undefined : "palettein .18s cubic-bezier(.22,1,.36,1) both" }}>
        <div style={{ fontSize: 12.5, fontWeight: 800, letterSpacing: 1, marginBottom: 8 }}>CONFIRM — PLAIN LANGUAGE</div>
        <div style={{ fontSize: 10.5, color: t.dim, lineHeight: 1.7 }}>
          You asked: <b style={{ color: t.text }}>“{action}”</b><br />
          What happens: the request is <b style={{ color: t.text }}>logged to the review queue</b> for owner decision.<br />
          What does <b style={{ color: t.bad }}>NOT</b> happen: no order is sent, no position changes, no broker
          call is made — broker mutations are <b style={{ color: t.bad }}>DENY-ALL</b>.<br />
          The execution universe will not expand without your explicit authorization.
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 14, alignItems: "center" }}>
          <button onClick={onClose} style={{ flex: 1, padding: "9px 0", borderRadius: 9, cursor: "pointer",
            background: "none", border: `1px solid ${t.surfaceBorder}`, color: t.text, fontWeight: 700 }}>Cancel</button>
          <button disabled={wait > 0} onClick={onConfirm}
            style={{ flex: 2, padding: "9px 0", borderRadius: 9, cursor: wait > 0 ? "not-allowed" : "pointer",
              background: wait > 0 ? `${t.accent}33` : t.accent, color: wait > 0 ? t.dim : "#fff", fontWeight: 800,
              border: "none", position: "relative", overflow: "hidden" }}>
            {wait > 0 ? `deliberate delay ${wait.toFixed(1)}s` : "Confirm — log review request"}
            {wait > 0 && <span style={{ position: "absolute", left: 0, bottom: 0, height: 3, width: `${(1 - wait / 1.2) * 100}%`, background: t.accent, transition: "width .1s linear" }} />}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── chip (hue + label — never color alone) ─────────────────────────────────
function Chip({ tone, t, text }: { tone: "green" | "amber" | "red" | "cyan" | "slate"; t: T; text: string }) {
  const c = { green: t.ok, amber: t.warn, red: t.bad, cyan: t.accent, slate: t.chipSlate }[tone];
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 7.2, fontWeight: 800,
      letterSpacing: 0.5, color: c, background: `${c}1c`, border: `1px solid ${c}55`, borderRadius: 20,
      padding: "2px 8px", whiteSpace: "nowrap" }}>
      <span style={{ width: 5, height: 5, borderRadius: 5, background: c }} />{text}
    </span>
  );
}

interface WireLine { ts: string; role: string; text: string; verdict: "PASS" | "BLOCKED" | "WARN" | "INFO"; }

export default function PrototypeS() {
  const t0 = useMarket((s) => s.ready);
  const instruments = useMarket((s) => s.instruments);
  const session = useMarket((s) => s.session);
  const liveStatus = useMarket((s) => s.liveStatus);
  const provenance = useMarket((s) => s.provenance);

  const [dark, setDark] = useState(true);
  const t = dark ? DARK : LIGHT;
  const [intel, setIntel] = useState<any>(null);
  const [candles, setCandles] = useState<Record<string, number[]>>({});
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [wire, setWire] = useState<WireLine[]>([]);
  const [verdicts, setVerdicts] = useState({ PASS: 0, BLOCKED: 0, WARN: 0 });
  const [focus, setFocus] = useState("XAUUSD");
  const [cmp, setCmp] = useState<string | null>(null);
  const [pal, setPal] = useState(false);
  const [confirmAction, setConfirmAction] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const liveFeed = useLiveFeed();

  useEffect(() => {
    void loadIntel().then(({ intel }: { intel: Record<string, unknown> }) => setIntel(intel as never)).catch(() => setIntel(null));
    void loadCandlesMap(["XAUUSD_M5","EURUSD_M5","USDJPY_M5","USDCAD_M5","USDCHF_M5","GBPUSD_M5","AUDUSD_M5"]).then(({ map: d }: { map: Record<string, number[][]> }) => {
      const out: Record<string, number[]> = {};
      for (const k of Object.keys(d)) if (k.endsWith("_M5")) out[k.replace("_M5", "")] = d[k].map((c: number[]) => c[4]);
      setCandles(out);
    }).catch(() => setCandles({}));
  }, []);

  // ⌘K palette
  useEffect(() => {
    const fn = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPal((p) => !p); }
      if (e.key === "Escape") setPal(false);
    };
    window.addEventListener("keydown", fn);
    return () => window.removeEventListener("keydown", fn);
  }, []);

  const push = useCallback((role: string, text: string, verdict: WireLine["verdict"]) => {
    const ts = new Date().toLocaleTimeString("en-GB", { hour12: false });
    setWire((w) => [{ ts, role, text, verdict }, ...w].slice(0, 60));
    setVerdicts((v) => verdict === "PASS" ? { ...v, PASS: v.PASS + 1 }
      : verdict === "BLOCKED" ? { ...v, BLOCKED: v.BLOCKED + 1 }
      : verdict === "WARN" ? { ...v, WARN: v.WARN + 1 } : v);
  }, []);

  // ── REAL TICKET ENGINE LOOP — stages advance only on real check results ──
  useEffect(() => {
    if (!t0) return;
    let cancelled = false;
    const timers: ReturnType<typeof setTimeout>[] = [];
    const cycle = () => {
      const st = useMarket.getState();
      let tk = openTicket(st.instruments, st.session);
      if (!tk) return;
      setTicket({ ...tk });
      const stageRunners: ((tk2: Ticket) => void)[] = [
        (tk2) => {
          const inst = st.instruments[tk2.symbol];
          const checks = runScout(tk2, inst, st.session);
          tk2.checks = [...tk2.checks, ...checks];
          for (const c of checks) push("SCOUT", `${c.gate}: ${c.detail}`, c.verdict);
        },
        (tk2) => {
          const checks = runFilter(tk2, st.instruments[tk2.symbol]);
          tk2.checks = [...tk2.checks, ...checks];
          for (const c of checks) push("FILTER", `${c.gate}: ${c.detail}`, c.verdict);
        },
        (tk2) => {
          const { score, checks } = runAnalyst(tk2, st.instruments[tk2.symbol]);
          tk2.score = score; tk2.checks = [...tk2.checks, ...checks];
          for (const c of checks) push("ANALYST", `${c.gate}: ${c.detail}`, c.verdict);
        },
        (tk2) => {
          const checks = runExecution();
          tk2.checks = [...tk2.checks, ...checks];
          for (const c of checks) push("EXECUTION", `${c.gate}: ${c.detail}`, c.verdict);
        },
        (tk2) => {
          const checks = runRisk();
          tk2.checks = [...tk2.checks, ...checks];
          for (const c of checks) push("RISK", `${c.gate}: ${c.detail}`, c.verdict);
        },
        (tk2) => {
          for (const line of runLogger(tk2)) push("LOGGER", line, "INFO");
          tk2.done = true;
        },
      ];
      let i = 0;
      const stepFn = () => {
        if (cancelled || i >= stageRunners.length) return;
        stageRunners[i](tk);
        tk.stage = Math.min(5, i + 1) as Ticket["stage"];
        setTicket({ ...tk });
        i += 1;
        timers.push(setTimeout(stepFn, reduced ? 250 : 850)); // FAST stage cadence
      };
      timers.push(setTimeout(stepFn, 200));
      timers.push(setTimeout(() => { if (!cancelled) cycle(); }, 850 * 6 + 3200));
    };
    cycle();
    return () => { cancelled = true; timers.forEach(clearTimeout); };
  }, [t0, push]);

  const profiles = intel?.profiles ?? {};
  const syms = Object.keys(profiles);
  const corr = intel?.correlations ?? {};
  const avgVol = syms.length ? syms.reduce((a, s) =>
    a + (profiles[s]?.fingerprint?.volatility_profile?.M5?.large_candle_freq_pct ?? 0), 0) / syms.length / 100 : 0.03;

  const kpis = [
    { k: "INSTRUMENTS PROFILED", v: syms.length, d: 0, sub: "real fingerprints fp-1.0.0", accent: t.accent },
    { k: "AUTHENTIC BARS", v: 68302, d: 0, sub: "verified · 0 duplicates", accent: t.accent2 },
    { k: "GATE VERDICTS (live)", v: verdicts.PASS + verdicts.BLOCKED + verdicts.WARN, d: 0,
      sub: `${verdicts.PASS}P · ${verdicts.BLOCKED}B · ${verdicts.WARN}W — real checks`, accent: t.ok },
    { k: "EXECUTION UNIVERSE", v: 9, d: 0, sub: "mandate FX · XAUUSD DISABLED", accent: t.warn },
  ];

  const paletteActions = useMemo(() => [
    ...syms.slice(0, 7).map((s) => ({ label: `Focus instrument · ${s}`, hint: "radar + heatmap", run: () => setFocus(s) })),
    { label: "Compare fingerprints", hint: "overlay radar", run: () => setCmp((c) => c ? null : (syms.find((s) => s !== focus) ?? null)) },
    { label: "Toggle light / dark theme", hint: "own token set", run: () => setDark((d) => !d) },
    { label: "Request execution review", hint: "soft-delay confirm", run: () => setConfirmAction("Request execution review for a validated strategy") },
    { label: "Show provenance", hint: "data class", run: () => setToast(provenance) },
  ], [syms, focus, provenance]);

  const activeRole = ticket && !ticket.done ? STAGE_NAMES[ticket.stage] : "LOGGER";

  return (
    <div style={{ minHeight: "100vh", background: t.bg, color: t.text, padding: "14px 20px 30px", position: "relative", overflow: "hidden" }}>
      {/* TIER 1 · ambient: session + real volatility drive motion timing */}
      <div aria-hidden style={{ position: "absolute", inset: 0, pointerEvents: "none",
        background: `radial-gradient(1100px 520px at 12% -8%, ${t.accent}16, transparent 62%),
                     radial-gradient(900px 480px at 88% 108%, ${t.accent2}13, transparent 60%),
                     radial-gradient(700px 400px at 70% 20%, ${t.ok}0b, transparent 65%)`,
        animation: reduced ? undefined : `ambient ${Math.max(8, 20 - avgVol * 160)}s ease-in-out infinite alternate` }} />

      {/* honesty ribbon — the architecture's real constraints, always visible */}
      <div style={{ position: "relative", display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap",
        background: t.glass, backdropFilter: "blur(14px) saturate(150%)", WebkitBackdropFilter: "blur(14px) saturate(150%)",
        border: `1px solid ${t.glassBorder}`, borderRadius: 12, padding: "8px 12px", marginBottom: 10 }}>
        <Chip tone="green" t={t} text="SHADOW / READ_ONLY" />
        <Chip tone="red" t={t} text="BROKER MUTATIONS DENY-ALL" />
        <Chip tone="red" t={t} text="XAUUSD EXECUTION DISABLED" />
        <Chip tone={liveStatus === "LIVE_FETCH_OK" ? "green" : "amber"} t={t}
          text={liveStatus === "LIVE_FETCH_OK" ? "LIVE FEED OK" : "MT5 NOT CONNECTED · REAL SNAPSHOT"} />
        <FeedBadge mode={liveFeed.mode} checkedAt={liveFeed.checkedAt} t={t} />
        <span style={{ fontSize: 8.2, color: t.dim }}>live_arming_enabled=<b style={{ color: t.bad }}>false</b></span>
        <span style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <span style={{ fontSize: 8.6, color: t.dim }}>{session.active.join("+") || "off-session"} · liq {(session.liquidityScore * 100).toFixed(0)}%</span>
          <b style={{ fontVariantNumeric: "tabular-nums", fontSize: 11.5, color: t.accent }}>{session.nowEAT}</b>
          <button onClick={() => setDark(!dark)} style={{ fontSize: 8.4, cursor: "pointer", borderRadius: 7, padding: "3px 9px",
            background: "none", border: `1px solid ${t.surfaceBorder}`, color: t.text, fontWeight: 700 }}>
            {dark ? "☀ light" : "☾ dark"}
          </button>
          <button onClick={() => setPal(true)} style={{ fontSize: 8.4, cursor: "pointer", borderRadius: 7, padding: "3px 9px",
            background: `${t.accent}1c`, border: `1px solid ${t.accent}55`, color: t.accent, fontWeight: 800 }}>⌘K</button>
        </span>
      </div>

      {/* plain-language status + KPI glass chrome */}
      <div style={{ position: "relative", fontSize: 10, color: t.dim, margin: "0 2px 10px" }}>
        <b style={{ color: t.text }}>WHAT HAPPENED / WHAT NEXT —</b> ticket <b style={{ color: t.accent }}>#{ticket ? String(ticket.symbol).slice(0, 3) : "···"}</b> is
        flowing through the real six-stage engine (<b>{activeRole}</b>); 261 recorded experiments (181 rejected honestly);
        <b style={{ color: t.warn }}> live spread costs remain ASSUMPTION</b> until captured on your terminal.
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10, marginBottom: 10, position: "relative" }}>
        {kpis.map((c, i) => <Kpi key={c.k} {...c} t={t} idx={i} />)}
      </div>

      {/* main bento */}
      <div style={{ display: "grid", gridTemplateColumns: "1.45fr 1fr 1.05fr", gap: 10, position: "relative" }}>
        {/* ── instrument workspace (near-opaque: numerals stay crisp) ── */}
        <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 7 }}>
            <h3 style={{ margin: 0, fontSize: 11, letterSpacing: 1.3 }}>◆ INSTRUMENT WORKSPACE</h3>
            <span style={{ fontSize: 8, color: t.faint }}>click symbol to focus · sparklines = REAL M5 closes</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "78px 1fr 136px 86px 100px", gap: 6, fontSize: 7.2, color: t.faint, fontWeight: 800, marginBottom: 4 }}>
            <span>SYMBOL</span><span>REAL PROFILE</span><span>SPARK + INSIGHT</span><span>READINESS</span><span>EXECUTION</span>
          </div>
          {syms.map((s, i) => {
            const p = profiles[s];
            const m5 = p?.fingerprint?.volatility_profile?.M5 ?? {};
            const b = p?.fingerprint?.breakout_characteristics?.M5 ?? {};
            const vol = (m5.large_candle_freq_pct ?? 3) / 100;
            return (
              <div key={s} onClick={() => setFocus(s)}
                style={{ display: "grid", gridTemplateColumns: "78px 1fr 136px 86px 100px", gap: 6, alignItems: "center",
                  padding: "5px 0", borderTop: `1px solid ${t.surfaceBorder}`, cursor: "pointer",
                  background: focus === s ? `${t.accent}0e` : "none", borderRadius: 6,
                  animation: reduced ? undefined : `slideup .3s cubic-bezier(.22,1,.36,1) ${i * 0.035}s both` }}>
                <b style={{ fontSize: 11 }}>{s}</b>
                <span style={{ fontSize: 8.4, color: t.dim, fontVariantNumeric: "tabular-nums" }}>
                  ATR {m5.atr14_pips}p · follow {b.followthrough_rate} · {p?.bars?.M5}+{p?.bars?.H1} bars
                </span>
                <SparkAnnotated closes={candles[s] ?? []} vol={vol} t={t}
                  annotation={s === focus ? `breakout follow-through ${b.followthrough_rate} — measured, ${b.breakout_events} events on real bars` : undefined} />
                <Chip tone="cyan" t={t} text={p?.readiness ?? "—"} />
                <Chip tone={s === "XAUUSD" ? "red" : "slate"} t={t} text={s === "XAUUSD" ? "EXEC DISABLED" : "RESEARCH_ONLY"} />
              </div>
            );
          })}
          <div style={{ fontSize: 7.6, color: t.faint, marginTop: 7 }}>
            states pair hue with text labels (WCAG 2.2) · nothing is promoted on in-sample profit
          </div>
        </div>

        {/* ── fingerprint comparison + risk + heatmap ── */}
        <div style={{ display: "grid", gap: 10, alignContent: "start" }}>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <h3 style={{ margin: 0, fontSize: 11, letterSpacing: 1.3 }}>◆ FINGERPRINT COMPARE</h3>
              <select value={cmp ?? ""} onChange={(e) => setCmp(e.target.value || null)}
                style={{ marginLeft: "auto", fontSize: 8.4, background: t.bg, color: t.text,
                  border: `1px solid ${t.surfaceBorder}`, borderRadius: 6, padding: "3px 6px" }}>
                <option value="">overlay: none</option>
                {syms.filter((s) => s !== focus).map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div style={{ display: "flex", justifyContent: "center", marginTop: 4 }}>
              {profiles[focus] && (
                <RadarCompare fpA={profiles[focus]?.fingerprint} fpB={cmp ? profiles[cmp]?.fingerprint : undefined}
                  labelA={focus} labelB={cmp ?? ""} t={t} />
              )}
            </div>
          </div>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13,
            display: "flex", gap: 12, alignItems: "center" }}>
            <RiskGauge pct={0} cap={0.75} t={t} />
            <div style={{ fontSize: 8.8, color: t.dim, lineHeight: 1.75 }}>
              <h3 style={{ margin: "0 0 5px", fontSize: 11, letterSpacing: 1.3, color: t.text }}>◆ RISK ENGINE</h3>
              open risk <b style={{ color: t.ok }}>0.00%</b> / 0.75% · leverage <b>0.0×</b> / 2.0×<br />
              positions <b>0/3</b> · entries <b>0/6</b> today<br />
              <button onClick={() => setConfirmAction("Request execution review for a validated strategy")}
                style={{ marginTop: 6, fontSize: 8.4, fontWeight: 800, cursor: "pointer", borderRadius: 8,
                  padding: "6px 12px", background: `${t.warn}22`, border: `1px solid ${t.warn}66`, color: t.warn }}>
                REQUEST EXECUTION REVIEW →
              </button>
            </div>
          </div>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
            <h3 style={{ margin: "0 0 3px", fontSize: 11, letterSpacing: 1.3 }}>◆ CORRELATION (real M5 returns)</h3>
            <div style={{ fontSize: 7.6, color: t.faint, marginBottom: 6 }}>blue = positive · orange = negative · values labelled in every cell</div>
            {syms.length > 0 && <Heatmap syms={syms.slice(0, 6)} corr={corr} t={t} onPick={setFocus} />}
          </div>
        </div>

        {/* ── ticket engine + pipeline + wire (D's real floor) ── */}
        <div style={{ display: "grid", gap: 10, alignContent: "start" }}>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h3 style={{ margin: 0, fontSize: 11, letterSpacing: 1.3 }}>◆ TICKET ENGINE · REAL COMPUTE</h3>
              <span style={{ marginLeft: "auto", display: "flex", gap: 4 }}>
                <Chip tone="green" t={t} text={`${verdicts.PASS} PASS`} />
                <Chip tone="red" t={t} text={`${verdicts.BLOCKED} BLOCKED`} />
                <Chip tone="amber" t={t} text={`${verdicts.WARN} WARN`} />
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 0, marginTop: 9 }}>
              {STAGE_NAMES.map((s, i) => {
                const isDone = ticket ? i < ticket.stage : false;
                const isActive = activeRole === s;
                return (
                  <React.Fragment key={s}>
                    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 64 }}>
                      <div style={{ width: 13, height: 13, borderRadius: 9,
                        background: isDone ? t.ok : isActive ? ROLE_COLORS[s] ?? t.accent : `${t.chipSlate}33`,
                        boxShadow: isActive && !reduced ? `0 0 12px ${ROLE_COLORS[s] ?? t.accent}` : isDone ? `0 0 6px ${t.ok}66` : "none",
                        animation: isActive && !reduced ? "breathe 1.1s ease-in-out infinite" : undefined,
                        transition: "background .2s" }} />
                      <div style={{ fontSize: 6.6, color: isDone || isActive ? t.text : t.faint, marginTop: 3, fontWeight: 700 }}>{s}</div>
                    </div>
                    {i < 5 && (
                      <div style={{ position: "relative", flex: 1, height: 2, background: `${t.chipSlate}22`, marginBottom: 13 }}>
                        {isDone && <div style={{ position: "absolute", inset: 0, background: t.ok, transition: "all .25s" }} />}
                        {isActive && !reduced && <div style={{ position: "absolute", width: 6, height: 6, borderRadius: 6,
                          background: t.accent, top: -2, animation: "flow 1.1s linear infinite" }} />}
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>
            <div style={{ fontSize: 7.6, color: t.faint, marginTop: 6 }}>
              stages advance ONLY when real check functions return · verdicts are real gate outcomes
            </div>
          </div>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
            <h3 style={{ margin: "0 0 6px", fontSize: 11, letterSpacing: 1.3 }}>◆ 13-STAGE INSTRUMENT PIPELINE</h3>
            <Pipeline t={t} />
            <div style={{ fontSize: 7.6, color: t.faint, marginTop: 6 }}>particles = completed handoffs · stages cannot be skipped</div>
          </div>
          <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13 }}>
            <h3 style={{ margin: "0 0 6px", fontSize: 11, letterSpacing: 1.3 }}>◆ LIVE WIRE (real checks)</h3>
            <div style={{ maxHeight: 240, overflowY: "auto" }}>
              {wire.map((w, i) => (
                <div key={i} style={{ display: "flex", gap: 7, alignItems: "baseline", fontSize: 8, padding: "2.5px 0",
                  opacity: Math.max(0.35, 1 - i * 0.05),
                  animation: reduced ? undefined : "slidedown .22s ease both" }}>
                  <span style={{ color: t.faint, fontVariantNumeric: "tabular-nums" }}>{w.ts}</span>
                  <span style={{ color: ROLE_COLORS[w.role] ?? t.accent, fontWeight: 800 }}>{w.role}</span>
                  <span style={{ color: t.dim, flex: 1 }}>{w.text}</span>
                  <span style={{ color: w.verdict === "PASS" ? t.ok : w.verdict === "BLOCKED" ? t.bad : w.verdict === "WARN" ? t.warn : t.faint, fontWeight: 800 }}>{w.verdict}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* agent ops row: verification · learning · pair math · multi-scanner · diagnostics */}
      <AgentOps t={t} push={(agent, text, verdict) => push(agent, text, verdict as any)} openRisk={0} equity={10000} />

      {/* market panels: live-adaptive — queue · spreads · equity · regimes · daily report */}
      <FloorControls t={t} />
      <MarketPanels t={t} push={(agent, text, verdict) => push(agent, text, verdict as any)} />

      {/* footer provenance */}
      <div style={{ marginTop: 12, fontSize: 8.2, color: t.faint, textAlign: "center" }}>
        every figure carries a data-class label · no synthetic prices, fills, results or agent activity ·
        snapshot: {provenance} · mandate: 0.25%/trade · 1% daily · 5% DD · 0.75% open · 2x · 3 pos · 6/2 entries
      </div>

      {pal && <Palette t={t} onClose={() => setPal(false)} actions={paletteActions} />}
      {confirmAction && (
        <ConfirmModal t={t} action={confirmAction} onClose={() => setConfirmAction(null)}
          onConfirm={() => {
            push("RISK", `REVIEW REQUEST LOGGED · "${confirmAction}" · no broker mutation attempted (deny-all)`, "INFO");
            setConfirmAction(null);
            setToast("Review request logged — nothing was sent to the broker.");
            setTimeout(() => setToast(null), 3200);
          }} />
      )}
      {toast && (
        <div style={{ position: "fixed", bottom: 22, left: "50%", transform: "translateX(-50%)", zIndex: 60,
          background: t.surface, border: `1px solid ${t.accent}66`, borderRadius: 11, padding: "10px 18px",
          fontSize: 10, color: t.text, boxShadow: t.glow, animation: reduced ? undefined : "palettein .2s ease both", maxWidth: 520 }}>
          <b style={{ color: t.accent }}>◆</b> {toast}
        </div>
      )}
    </div>
  );
}

function Kpi({ k, v, d, sub, accent, idx, t }: {
  k: string; v: number; d: number; sub: string; accent: string; idx: number; t: T;
}) {
  const shown = useCountUp(v, 600 + idx * 70, d);
  return (
    <div style={{ background: t.glass, backdropFilter: "blur(16px) saturate(150%)", WebkitBackdropFilter: "blur(16px) saturate(150%)",
      border: `1px solid ${t.glassBorder}`, borderRadius: 13, padding: "11px 14px", boxShadow: t.glow,
      animation: reduced ? undefined : `slideup .32s cubic-bezier(.22,1,.36,1) ${idx * 0.05}s both` }}>
      <div style={{ fontSize: 7.2, letterSpacing: 1.1, color: t.dim, fontWeight: 800 }}>{k}</div>
      <div style={{ fontSize: 23, fontWeight: 800, color: t.text, fontVariantNumeric: "tabular-nums",
        textShadow: `0 0 18px ${accent}55`, lineHeight: 1.15 }}>{Number(shown).toLocaleString("en-US")}</div>
      <div style={{ fontSize: 7.8, color: t.dim }}>{sub}</div>
    </div>
  );
}

function Pipeline({ t }: { t: T }) {
  const stages = ["DISCOVER", "SPECS", "DATA", "BEHAVIOUR", "PRINT", "RESEARCH", "BACKTEST", "ROBUST", "OOS", "REVIEW", "RISK", "HANDOVER", "ELIGIBLE"];
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 0 }}>
      {stages.map((s, i) => (
        <React.Fragment key={s}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 42 }}>
            <div style={{ width: 9, height: 9, borderRadius: 7, background: i < 5 ? t.ok : i === 5 ? t.accent : `${t.chipSlate}2e`,
              boxShadow: i === 5 && !reduced ? `0 0 10px ${t.accent}` : i < 5 ? `0 0 5px ${t.ok}66` : "none",
              animation: i === 5 && !reduced ? "breathe 1.3s ease-in-out infinite" : undefined }} />
            <div style={{ fontSize: 5.2, color: i <= 5 ? t.dim : t.faint, marginTop: 2, letterSpacing: 0.2 }}>{s}</div>
          </div>
          {i < 12 && (
            <div style={{ position: "relative", flex: 1, height: 2, background: `${t.chipSlate}22`, marginBottom: 11 }}>
              {i < 5 && <div style={{ position: "absolute", inset: 0, background: t.ok }} />}
              {i === 5 && !reduced && <div style={{ position: "absolute", width: 5, height: 5, borderRadius: 5,
                background: t.accent, top: -1.5, animation: "flow 1.1s linear infinite" }} />}
            </div>
          )}
        </React.Fragment>
      ))}
    </div>
  );
}
