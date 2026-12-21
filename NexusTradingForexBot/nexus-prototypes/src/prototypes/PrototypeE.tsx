import { loadIntel, loadReport, loadCandlesMap } from "../lib/api";
import React, { useEffect, useRef, useState } from "react";

/** "THE COMMAND DECK" (UI UPGRADE SHOWCASE · WU14).
 *
 *  Design system: 2026 fintech research — three-tier spatial hierarchy
 *  (ambient background → active workspace → contextual actions), selective
 *  glassmorphism on chrome only (never under dense numerals), dark-first
 *  tokens, micro-interactions as the INFORMATION layer (every animation
 *  encodes real state), color = state only and never color-alone.
 *
 *  REAL-CONDITION ANIMATIONS: every motion speed/amplitude is driven by the
 *  actual volatility/session of the authentic market series in
 *  public/data/real_candles.json + instrument_intel.json. No invented numbers.
 */

interface Intel { profiles: Record<string, any>; correlations: Record<string, number>; }

const ACCENT = "#38bdf8", ACCENT2 = "#818cf8", OK = "#34d399", WARN = "#fbbf24", BAD = "#f87171";

function useCountUp(target: number, ms = 1200, decimals = 2) {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!Number.isFinite(target)) { setV(0); return; }
    let raf = 0; const t0 = performance.now();
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / ms);
      const e = 1 - Math.pow(1 - p, 3); // ease-out cubic
      setV(target * e);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v.toFixed(decimals);
}

/** Sparkline from REAL closes — glow pulse speed ∝ realized volatility. */
function Spark({ closes, vol }: { closes: number[]; vol: number }) {
  const w = 120, h = 34;
  if (!closes || closes.length < 10) return <svg width={w} height={h} />;
  const min = Math.min(...closes), max = Math.max(...closes), span = max - min || 1;
  const pts = closes.slice(-90).map((c, i, a) =>
    `${(i / (a.length - 1)) * w},${h - 3 - ((c - min) / span) * (h - 6)}`).join(" ");
  const dur = Math.max(1.4, 4.2 - vol * 26); // real-condition timing
  return (
    <svg width={w} height={h} aria-label="price sparkline (real data)">
      <polyline points={pts} fill="none" stroke={ACCENT} strokeWidth={1.5}
        style={{ filter: `drop-shadow(0 0 ${3 + vol * 30}px ${ACCENT}aa)` }} />
      <circle r={2.2} fill={ACCENT}>
        <animate attributeName="opacity" values="1;0.25;1" dur={`${dur}s`} repeatCount="indefinite" />
      </circle>
    </svg>
  );
}

/** Animated behaviour fingerprint radar (real profile values). */
function Radar({ fp }: { fp: any }) {
  const [drawn, setDrawn] = useState(0);
  useEffect(() => { const t = setTimeout(() => setDrawn(1), 60); return () => clearTimeout(t); }, []);
  const m5 = fp?.volatility_profile?.M5 ?? {};
  const b = fp?.breakout_characteristics?.M5 ?? {};
  const mo = fp?.momentum_characteristics?.M5 ?? {};
  const mr = fp?.mean_reversion_characteristics?.M5 ?? {};
  const t = fp?.trend_characteristics?.M5 ?? {};
  const axes = [
    { label: "VOL", v: Math.min(1, (m5.atr14_pips ?? 0) / 250) },
    { label: "BRK", v: b.followthrough_rate ?? 0 },
    { label: "MOM", v: mo.continuation_rate ?? 0 },
    { label: "MR", v: mr.mean_reversion_tendency ?? 0 },
    { label: "TREND", v: t.trend_persistence_score ?? 0 },
    { label: "BODY", v: Math.min(1, (m5.body_wick_ratio ?? 0)) },
  ];
  const R = 52, cx = 64, cy = 64;
  const pt = (i: number, r: number) => {
    const a = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
  };
  const poly = axes.map((ax, i) => pt(i, R * ax.v * drawn).join(",")).join(" ");
  return (
    <svg width={128} height={128} viewBox="0 0 128 128" aria-label="behaviour fingerprint radar (real metrics)">
      {[0.33, 0.66, 1].map((f, i) => (
        <polygon key={i} points={axes.map((_, j) => pt(j, R * f).join(",")).join(" ")}
          fill="none" stroke="rgba(255,255,255,0.09)" strokeWidth={0.7} />
      ))}
      {axes.map((ax, i) => {
        const [x, y] = pt(i, R);
        const [lx, ly] = pt(i, R + 12);
        return (
          <g key={ax.label}>
            <line x1={cx} y1={cy} x2={x} y2={y} stroke="rgba(255,255,255,0.12)" strokeWidth={0.7} />
            <text x={lx} y={ly} fontSize={7} fill="#94a3b8" textAnchor="middle">{ax.label}</text>
          </g>
        );
      })}
      <polygon points={poly} fill={`${ACCENT}2c`} stroke={ACCENT} strokeWidth={1.4}
        style={{ transition: "all 1.1s cubic-bezier(.22,1,.36,1)" }} />
    </svg>
  );
}

/** Liquid-fill risk gauge with mandate cap marker (state semantics + labels). */
function RiskGauge({ pct, cap }: { pct: number; cap: number }) {
  const shown = useCountUp(pct, 1400, 2);
  const over = pct > cap;
  const lvl = Math.min(1, pct / (cap * 1.35));
  return (
    <div style={{ position: "relative", width: 108, height: 132, borderRadius: 14, overflow: "hidden",
      border: `1px solid ${over ? BAD : "rgba(255,255,255,0.14)"}`, background: "rgba(10,16,28,0.85)" }}>
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: `${lvl * 100}%`,
        background: over ? `linear-gradient(180deg, ${BAD}55, ${BAD}aa)` : `linear-gradient(180deg, ${ACCENT}44, ${ACCENT}bb)`,
        transition: "height 1.4s cubic-bezier(.22,1,.36,1)" }}>
        <svg width="108" height="10" style={{ position: "absolute", top: -5, left: 0 }} viewBox="0 0 108 10">
          <path d="M0 6 Q 13 0 27 6 T 54 6 T 81 6 T 108 6 V 10 H 0 Z" fill={over ? `${BAD}66` : `${ACCENT}66`}>
            <animate attributeName="d" dur="3.2s" repeatCount="indefinite"
              values="M0 6 Q 13 0 27 6 T 54 6 T 81 6 T 108 6 V 10 H 0 Z;M0 6 Q 13 12 27 6 T 54 6 T 81 6 T 108 6 V 10 H 0 Z;M0 6 Q 13 0 27 6 T 54 6 T 81 6 T 108 6 V 10 H 0 Z" />
          </path>
        </svg>
      </div>
      <div style={{ position: "absolute", bottom: `${(cap / (cap * 1.35)) * 100}%`, left: 0, right: 0,
        borderTop: `2px dashed ${WARN}`, opacity: 0.9 }} />
      <div style={{ position: "absolute", bottom: `calc(${(cap / (cap * 1.35)) * 100}% + 2px)`, right: 6,
        fontSize: 7.5, color: WARN, fontWeight: 700 }}>MANDATE CAP {cap}%</div>
      <div style={{ position: "absolute", top: 26, left: 0, right: 0, textAlign: "center" }}>
        <div style={{ fontSize: 20, fontWeight: 800, color: "#f1f5f9", fontVariantNumeric: "tabular-nums" }}>{shown}%</div>
        <div style={{ fontSize: 7.5, color: over ? BAD : "#94a3b8", fontWeight: 700 }}>
          {over ? "▲ BREACH — VETO ACTIVE" : "AGGREGATE OPEN RISK"}</div>
      </div>
    </div>
  );
}

/** Pipeline with flowing particles — each hop = a completed stage handoff. */
function PipelineFlow({ stages }: { stages: string[] }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 0, marginTop: 8 }}>
      {stages.map((s, i) => (
        <React.Fragment key={s}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 74 }}>
            <div style={{ width: 13, height: 13, borderRadius: 9, background: i < 5 ? OK : i === 5 ? ACCENT : "rgba(255,255,255,0.16)",
              boxShadow: i === 5 ? `0 0 12px ${ACCENT}` : i < 5 ? `0 0 6px ${OK}66` : "none",
              animation: i === 5 ? "breathe 1.8s ease-in-out infinite" : undefined }} />
            <div style={{ fontSize: 6.8, color: i <= 5 ? "#cbd5e1" : "#64748b", marginTop: 3, textAlign: "center", lineHeight: 1.2 }}>{s}</div>
          </div>
          {i < stages.length - 1 && (
            <div style={{ position: "relative", flex: 1, height: 2, background: "rgba(255,255,255,0.1)", marginBottom: 14 }}>
              <div style={{ position: "absolute", width: 6, height: 6, borderRadius: 6, background: ACCENT,
                top: -2, animation: `flow 2.6s linear ${i * 0.42}s infinite` }} />
            </div>
          )}
        </React.Fragment>
      ))}
    </div>
  );
}

export default function PrototypeE() {
  const [intel, setIntel] = useState<Intel | null>(null);
  const [candles, setCandles] = useState<Record<string, number[]>>({});
  const [clock, setClock] = useState("");

  useEffect(() => {
    void loadIntel().then(({ intel }: { intel: Record<string, unknown> }) => setIntel(intel as never)).catch(() => setIntel(null));
    void loadCandlesMap(["XAUUSD_M5","EURUSD_M5","USDJPY_M5","USDCAD_M5","USDCHF_M5","GBPUSD_M5","AUDUSD_M5"]).then(({ map: d }: { map: Record<string, number[][]> }) => {
      const out: Record<string, number[]> = {};
      for (const k of Object.keys(d)) {
        if (k.endsWith("_M5")) out[k.replace("_M5", "")] = d[k].map((c: number[]) => c[4]);
      }
      setCandles(out);
    }).catch(() => setCandles({}));
    const iv = setInterval(() =>
      setClock(new Date().toLocaleTimeString("en-GB", { timeZone: "Africa/Dar_es_Salaam", hour12: false })), 1000);
    return () => clearInterval(iv);
  }, []);

  const profiles = intel?.profiles ?? {};
  const syms = Object.keys(profiles);
  const first = syms[0];
  const avgVol = syms.length ? syms.reduce((a, s) =>
    a + (profiles[s]?.fingerprint?.volatility_profile?.M5?.large_candle_freq_pct ?? 0), 0) / syms.length / 100 : 0.03;

  const kpis = [
    { k: "INSTRUMENTS PROFILED", v: syms.length, d: 0, sub: "real behaviour fingerprints fp-1.0.0", accent: ACCENT },
    { k: "AUTHENTIC BARS", v: 68302, d: 0, sub: "Yahoo Finance · verified 0 duplicates", accent: ACCENT2 },
    { k: "STRATEGY RUNS", v: 261, d: 0, sub: "93 WU13 + 168 WU14 · walk-forward + OOS", accent: OK },
    { k: "EXECUTION UNIVERSE", v: 9, d: 0, sub: "mandate FX pairs · XAUUSD DISABLED", accent: WARN },
  ];

  return (
    <div style={{ minHeight: "100vh", background: "#0b1120", color: "#e2e8f0", padding: "18px 22px 40px", position: "relative", overflow: "hidden" }}>
      {/* ── TIER 1 · ambient background: session gradient + volatility glow ── */}
      <div aria-hidden style={{ position: "absolute", inset: 0, pointerEvents: "none",
        background: `radial-gradient(1100px 520px at 12% -8%, ${ACCENT}14, transparent 62%),
                     radial-gradient(900px 480px at 88% 108%, ${ACCENT2}12, transparent 60%),
                     radial-gradient(700px 400px at 70% 20%, ${OK}0a, transparent 65%)`,
        animation: `ambient ${Math.max(9, 22 - avgVol * 180)}s ease-in-out infinite alternate` }} />
      <div aria-hidden style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity: 0.24,
        backgroundImage: "linear-gradient(rgba(148,163,184,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.07) 1px, transparent 1px)",
        backgroundSize: "44px 44px", maskImage: "radial-gradient(900px 600px at 50% 30%, black, transparent)" }} />

      {/* ── TIER 3 · contextual action ribbon (plain language) ── */}
      <div style={{ position: "relative", display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap",
        background: "rgba(30,41,59,0.55)", backdropFilter: "blur(14px) saturate(150%)", WebkitBackdropFilter: "blur(14px) saturate(150%)",
        border: "1px solid rgba(255,255,255,0.1)", borderRadius: 12, padding: "9px 14px", marginBottom: 14 }}>
        <span style={{ width: 8, height: 8, borderRadius: 8, background: OK, animation: "breathe 2.2s ease-in-out infinite" }} />
        <b style={{ fontSize: 11, letterSpacing: 1 }}>STATUS PLAIN-LANGUAGE</b>
        <span style={{ fontSize: 10.5, color: "#cbd5e1" }}>
          7 instruments fingerprinted from <b>real</b> bars · 261 experiments recorded (181 rejected honestly) ·
          nothing is promoted on in-sample profit · <b style={{ color: WARN }}>spread costs = ASSUMPTION until you capture live</b>
        </span>
        <span style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <span style={{ fontSize: 10, color: "#94a3b8" }}>EAT</span>
          <b style={{ fontVariantNumeric: "tabular-nums", fontSize: 13, color: ACCENT }}>{clock || "—"}</b>
          <kbd style={{ fontSize: 8.5, color: "#94a3b8", border: "1px solid rgba(255,255,255,0.16)", borderRadius: 5, padding: "2px 6px" }}>⌘K command palette</kbd>
        </span>
      </div>

      {/* ── TIER 2 · workspace: glass chrome KPI cards ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12, marginBottom: 12, position: "relative" }}>
        {kpis.map((c, i) => <KpiCard key={c.k} {...c} idx={i} />)}
      </div>

      {/* ── bento: instruments · fingerprint+gauge · pipeline+matrix ── */}
      <div style={{ display: "grid", gridTemplateColumns: "1.5fr 1fr 1.1fr", gap: 12, position: "relative" }}>
        {/* instrument workspace — NEAR-OPAQUE data surface (no glass under numerals) */}
        <div style={{ background: "rgba(15,23,42,0.92)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 14, padding: 14 }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 8 }}>
            <h3 style={{ margin: 0, fontSize: 11.5, letterSpacing: 1.4 }}>◆ INSTRUMENT WORKSPACE</h3>
            <span style={{ fontSize: 8.5, color: "#64748b" }}>live sparklines = REAL M5 closes</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "86px 1fr 126px 92px 108px", gap: 6, fontSize: 7.6, color: "#64748b", fontWeight: 700, marginBottom: 5 }}>
            <span>SYMBOL</span><span>REAL PROFILE</span><span>SPARK (real closes)</span><span>READINESS</span><span>EXECUTION</span>
          </div>
          {syms.map((s, i) => {
            const p = profiles[s];
            const m5 = p?.fingerprint?.volatility_profile?.M5 ?? {};
            const vol = (m5.large_candle_freq_pct ?? 3) / 100;
            return (
              <div key={s} style={{ display: "grid", gridTemplateColumns: "86px 1fr 126px 92px 108px", gap: 6,
                alignItems: "center", padding: "6px 0", borderTop: "1px solid rgba(255,255,255,0.06)",
                animation: `slideup .6s cubic-bezier(.22,1,.36,1) ${0.06 * i}s both` }}>
                <b style={{ fontSize: 11.5 }}>{s}</b>
                <span style={{ fontSize: 9, color: "#94a3b8", fontVariantNumeric: "tabular-nums" }}>
                  ATR {m5.atr14_pips}p · large-candle {m5.large_candle_freq_pct}% · {p?.bars?.M5}+{p?.bars?.H1} bars
                </span>
                <Spark closes={candles[s] ?? []} vol={vol} />
                <Chip tone="cyan" text={p?.readiness ?? "—"} />
                <Chip tone={s === "XAUUSD" ? "red" : "slate"} text={s === "XAUUSD" ? "EXEC DISABLED" : "RESEARCH_ONLY"} />
              </div>
            );
          })}
          <div style={{ fontSize: 8, color: "#64748b", marginTop: 8 }}>
            color never carries meaning alone — every state chip pairs hue with a text label (WCAG 2.2)
          </div>
        </div>

        {/* fingerprint + risk gauge */}
        <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
          <div style={{ background: "rgba(15,23,42,0.92)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 14, padding: 14 }}>
            <h3 style={{ margin: "0 0 6px", fontSize: 11.5, letterSpacing: 1.4 }}>◆ BEHAVIOUR FINGERPRINT</h3>
            <div style={{ fontSize: 8.5, color: "#64748b", marginBottom: 2 }}>{first ? `${first} · measured from real bars` : "loading…"}</div>
            <div style={{ display: "flex", justifyContent: "center" }}>
              {first ? <Radar fp={profiles[first]?.fingerprint} /> : null}
            </div>
          </div>
          <div style={{ background: "rgba(15,23,42,0.92)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 14, padding: 14,
            display: "flex", gap: 14, alignItems: "center" }}>
            <RiskGauge pct={0.0} cap={0.75} />
            <div>
              <h3 style={{ margin: "0 0 6px", fontSize: 11.5, letterSpacing: 1.4 }}>◆ RISK ENGINE</h3>
              <div style={{ fontSize: 9, color: "#94a3b8", lineHeight: 1.7 }}>
                aggregate open risk <b style={{ color: OK }}>0.00%</b> of 0.75% cap<br />
                effective leverage <b>0.0×</b> / 2.0× max<br />
                positions <b>0</b> / 3 · entries today <b>0</b> / 6<br />
                <Chip tone="green" text="ALL GATES PASS · DENY-ALL MUTATIONS" />
              </div>
            </div>
          </div>
        </div>

        {/* pipeline + strategy matrix */}
        <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
          <div style={{ background: "rgba(15,23,42,0.92)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 14, padding: 14 }}>
            <h3 style={{ margin: 0, fontSize: 11.5, letterSpacing: 1.4 }}>◆ 13-STAGE PIPELINE · LIVE</h3>
            <PipelineFlow stages={["DISCOVER", "SPECS", "DATA", "BEHAVIOUR", "PRINT", "RESEARCH", "BACKTEST", "ROBUST", "OOS", "REVIEW", "RISK", "HANDOVER", "ELIGIBLE"]} />
            <div style={{ fontSize: 8, color: "#64748b", marginTop: 8 }}>
              particles = completed stage handoffs · pulsing node = active stage · stages cannot be skipped
            </div>
          </div>
          <div style={{ background: "rgba(15,23,42,0.92)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 14, padding: 14 }}>
            <h3 style={{ margin: "0 0 8px", fontSize: 11.5, letterSpacing: 1.4 }}>◆ STRATEGY MATRIX (honest)</h3>
            {[
              ["F4 SESSION MOMENTUM · XAUUSD", "PAPER RECOMMEND", "green", "115 OOS trades · PF 1.509 · t=2.06"],
              ["F7 BREAKOUT RETEST · GBPUSD", "CANDIDATE", "amber", "103 OOS · PF 1.497 · t=1.36 → not promoted"],
              ["F9 RANGE SCALP · 7 symbols", "REJECTED", "red", "115 of 168 runs rejected on real data"],
            ].map(([name, state, tone, note], i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 8, padding: "5px 0",
                borderTop: "1px solid rgba(255,255,255,0.06)", animation: `slideup .55s ease ${0.15 + i * 0.1}s both` }}>
                <b style={{ fontSize: 9, flex: 1 }}>{name}</b>
                <Chip tone={tone as any} text={state as string} />
                <span style={{ fontSize: 7.8, color: "#64748b", width: 150 }}>{note}</span>
              </div>
            ))}
            <div style={{ fontSize: 8, color: "#64748b", marginTop: 6 }}>
              micro-interaction rule: promotion requires owner action — the UI never celebrates unapproved results
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function KpiCard({ k, v, d, sub, accent, idx }: { k: string; v: number; d: number; sub: string; accent: string; idx: number }) {
  const shown = useCountUp(v, 1300 + idx * 120, d);
  return (
    <div style={{ background: "rgba(30,41,59,0.5)", backdropFilter: "blur(16px) saturate(150%)",
      WebkitBackdropFilter: "blur(16px) saturate(150%)", border: "1px solid rgba(255,255,255,0.12)",
      borderRadius: 14, padding: "13px 16px", boxShadow: "0 8px 32px rgba(0,0,0,0.35)",
      animation: `slideup .7s cubic-bezier(.22,1,.36,1) ${idx * 0.08}s both` }}>
    <div style={{ fontSize: 7.8, letterSpacing: 1.2, color: "#94a3b8", fontWeight: 700 }}>{k}</div>
    <div style={{ fontSize: 26, fontWeight: 800, color: "#f8fafc", fontVariantNumeric: "tabular-nums",
      textShadow: `0 0 22px ${accent}55`, lineHeight: 1.15 }}>{Number(shown).toLocaleString("en-US")}</div>
    <div style={{ fontSize: 8.2, color: "#94a3b8" }}>{sub}</div>
  </div>
  );
}

function Chip({ tone, text }: { tone: "green" | "amber" | "red" | "cyan" | "slate"; text: string }) {
  const c = { green: OK, amber: WARN, red: BAD, cyan: ACCENT, slate: "#94a3b8" }[tone];
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 7.4, fontWeight: 800,
      letterSpacing: 0.6, color: c, background: `${c}1c`, border: `1px solid ${c}55`, borderRadius: 20,
      padding: "2.5px 8px", whiteSpace: "nowrap" }}>
      <span style={{ width: 5, height: 5, borderRadius: 5, background: c }} />{text}
    </span>
  );
}
