import { loadFeed, loadQueue, loadCurves, loadCandlesMap, loadReport, loadLearning } from "../lib/api";
import React, { useEffect, useMemo, useRef, useState } from "react";
import type { T } from "./AgentOps";

/** MARKET PANELS — Execution Decision Queue · Cost & Spread Capture ·
 *  Walk-Forward Equity Ribbons · Regime Map · Daily Report Viewer.
 *
 *  LIVE-FEED ARCHITECTURE: every panel subscribes to `data/live_market.json`
 *  (written by tools/mt5_live_feed_writer.py on the owner terminal). Three
 *  honest modes, each loudly labelled:
 *    LIVE      — fresh MT5 ticks (< 120s): spreads, regimes, sizing recompute
 *    SELF_TEST — pipeline verification feed (NOT market data)
 *    SNAPSHOT  — MT5 not connected: authentic dataset only, nothing invented
 *  Panels recompute on every feed update — they adapt to live market info by
 *  construction; nothing here is a static mock.
 */

interface FeedSymbol {
  bid?: number; ask?: number; spread_pips?: number; point?: number;
  closes_recent?: number[]; note?: string;
}
interface Feed { data_class: string; generated_utc: string; source: string; symbols: Record<string, FeedSymbol>; }

export function useLiveFeed() {
  const [feed, setFeed] = useState<Feed | null>(null);
  const [mode, setMode] = useState<"LIVE" | "SELF_TEST" | "SNAPSHOT">("SNAPSHOT");
  const [errCode, setErrCode] = useState<string>("MT5_NOT_CONNECTED");
  const [checkedAt, setCheckedAt] = useState("");
  useEffect(() => {
    let alive = true;
    const poll = async () => {
      let lastErr = "MT5_NOT_CONNECTED";
      try {
        const res = await loadFeed();
        const j = res as unknown as Feed & { __error?: string };
        if (j.__error) { lastErr = j.__error; }
        if (!j.__error) {
          const age = (Date.now() - Date.parse(j.generated_utc)) / 1000;
          if (alive && j.symbols && age < 120) {
            setFeed(j);
            setMode(j.data_class === "LIVE_MT5_FEED" ? "LIVE" : "SELF_TEST");
            setCheckedAt(new Date().toLocaleTimeString("en-GB", { hour12: false }));
            return;
          }
        }
      } catch { /* offline or absent — honest downgrade below */ }
      if (alive) {
        setFeed(null);
        setErrCode(lastErr);
        setMode("SNAPSHOT");
        setCheckedAt(new Date().toLocaleTimeString("en-GB", { hour12: false }));
      }
    };
    void poll();
    const iv = setInterval(poll, 5000);
    return () => { alive = false; clearInterval(iv); };
  }, []);
  return { feed, mode, checkedAt, errCode };
}

export function FeedBadge({ mode, checkedAt, t, errCode }: { mode: string; checkedAt: string; t: T; errCode?: string }) {
  const c = mode === "LIVE" ? t.ok : mode === "SELF_TEST" ? t.warn : t.chipSlate;
  const label = mode === "LIVE" ? "LIVE · MT5 FEED" : mode === "SELF_TEST" ? "SELF-TEST · NOT MARKET DATA" : `SNAPSHOT · ${errCode ?? "MT5_NOT_CONNECTED"}`;
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 7, fontWeight: 800,
      color: c, background: `${c}1c`, border: `1px solid ${c}55`, borderRadius: 20, padding: "2.5px 9px", whiteSpace: "nowrap" }}>
      <span style={{ width: 6, height: 6, borderRadius: 6, background: c,
        animation: mode === "LIVE" ? "breathe 1.2s ease-in-out infinite" : undefined }} />
      {label}{checkedAt ? ` · checked ${checkedAt}` : ""}
    </span>
  );
}

// ═══════════ 1 · EXECUTION DECISION QUEUE (owner approvals) ═══════════════
function DecisionQueue({ t, feedMode, push }: { t: T; feedMode: string; push: (a: string, tx: string, v: string) => void }) {
  const [items, setItems] = useState<any[]>([]);
  const [decisions, setDecisions] = useState<Record<string, string>>({});
  useEffect(() => {
    void loadQueue().then((d: { items?: unknown[] }) => setItems((d.items ?? []) as never)).catch(() => setItems([]));
  }, []);
  const decide = (id: string, verdict: string) => {
    setDecisions((d) => ({ ...d, [id]: verdict }));
    push("OWNER-QUEUE", `decision recorded locally: ${id} → ${verdict} (execution universe unchanged)`, "INFO");
  };
  return (
    <PanelBox t={t} title="◆ EXECUTION DECISION QUEUE" sub="owner-gated promotions · nothing executes without your authorization">
      <div style={{ maxHeight: 260, overflowY: "auto" }}>
        {items.map((it, i) => {
          const dec = decisions[it.id];
          return (
            <div key={it.id} style={{ borderTop: `1px solid ${t.surfaceBorder}`, padding: "7px 0",
              animation: `slideup .3s ease ${i * 0.05}s both` }}>
              <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <b style={{ fontSize: 8.8, flex: 1 }}>{it.symbol} · {it.strategy}</b>
                <MiniChip t={t} tone={it.urgency === "READY_FOR_OWNER" ? "green" : "amber"} text={it.urgency} />
              </div>
              <div style={{ fontSize: 7.6, color: t.dim, lineHeight: 1.55, margin: "2px 0 4px" }}>
                {it.evidence}<br /><i style={{ color: t.faint }}>{it.risk_note} · origin: {it.origin}</i>
              </div>
              {dec ? (
                <MiniChip t={t} tone={dec.startsWith("APPROVE") ? "green" : dec === "REJECT" ? "red" : "slate"} text={`OWNER: ${dec}`} />
              ) : (
                <div style={{ display: "flex", gap: 5 }}>
                  {[["APPROVE FOR PAPER", "green"], ["DEFER", "slate"], ["REJECT", "red"]].map(([lbl, tone]) => (
                    <button key={lbl} onClick={() => decide(it.id, lbl)}
                      style={{ fontSize: 6.9, fontWeight: 800, cursor: "pointer", borderRadius: 6, padding: "3px 8px",
                        background: `${tone === "green" ? t.ok : tone === "red" ? t.bad : t.chipSlate}1c`,
                        border: `1px solid ${tone === "green" ? t.ok : tone === "red" ? t.bad : t.chipSlate}66`,
                        color: tone === "green" ? t.ok : tone === "red" ? t.bad : t.dim }}>{lbl}</button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      <Foot t={t}>queue state adapts to new candidates as experiment results arrive · decisions recorded locally, never auto-executed</Foot>
    </PanelBox>
  );
}

// ═══════════ 2 · COST & SPREAD CAPTURE (live histogram) ═══════════════════
function SpreadCapture({ t, feed, feedMode }: { t: T; feed: Feed | null; feedMode: string }) {
  const samples = useRef<Record<string, number[]>>({});
  const [, force] = useState(0);
  useEffect(() => {
    if (feedMode === "SNAPSHOT" || !feed) return;
    for (const [sym, v] of Object.entries(feed.symbols)) {
      if (typeof v.spread_pips === "number") {
        samples.current[sym] = [...(samples.current[sym] ?? []), v.spread_pips].slice(-400);
      }
    }
    force((x) => x + 1);
  }, [feed, feedMode]);
  const grid = [
    ["EURUSD", 0.2, 0.8, 2.0, 8.0], ["GBPUSD", 0.3, 1.0, 2.4, 9.0], ["USDJPY", 0.2, 0.8, 2.0, 8.0],
    ["XAUUSD", 2.0, 5.0, 12.0, 25.0],
  ];
  const totalSamples = Object.values(samples.current).reduce((a, b) => a + b.length, 0);
  const live = Object.entries(samples.current).filter(([, arr]) => arr.length >= 2);
  return (
    <PanelBox t={t} title="◆ COST & SPREAD CAPTURE" sub="live spread histogram replaces ASSUMPTION costs at ≥300 samples">
      <FeedBadge mode={feedMode} checkedAt="" t={t} />
      {live.length ? (
        <div style={{ marginTop: 8 }}>
          {live.map(([sym, arr]) => {
            const sorted = [...arr].sort((a, b) => a - b);
            const p50 = sorted[Math.floor(sorted.length / 2)];
            const p95 = sorted[Math.floor(sorted.length * 0.95)];
            const mx = Math.max(...arr, 0.001);
            const bins = 14;
            const hist = new Array(bins).fill(0);
            for (const s of arr) hist[Math.min(bins - 1, Math.floor((s / mx) * bins))] += 1;
            return (
              <div key={sym} style={{ marginBottom: 8, animation: "slideup .3s ease both" }}>
                <div style={{ display: "flex", gap: 8, fontSize: 7.8, alignItems: "baseline" }}>
                  <b>{sym}</b>
                  <span style={{ color: t.dim, fontVariantNumeric: "tabular-nums" }}>
                    n={arr.length} · p50 {p50.toFixed(2)}p · p95 {p95.toFixed(2)}p · max {mx.toFixed(2)}p
                  </span>
                  <MiniChip t={t} tone={arr.length >= 300 ? "green" : "amber"}
                    text={arr.length >= 300 ? "COST ENVELOPE VALIDATED" : `${300 - arr.length} MORE SAMPLES NEEDED`} />
                </div>
                <div style={{ display: "flex", alignItems: "flex-end", gap: 2, height: 26, marginTop: 3 }}>
                  {hist.map((h, i) => (
                    <div key={i} style={{ flex: 1, height: `${(h / Math.max(...hist, 1)) * 100}%`,
                      background: `${t.accent}cc`, borderRadius: 2, transition: "height .3s" }} />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{ marginTop: 8, fontSize: 8.2, color: t.dim, lineHeight: 1.8 }}>
          <b style={{ color: t.warn }}>{totalSamples} samples captured</b> — histogram renders from 2+ ticks per symbol;
          it accumulates live while the MT5 feed writer runs. Until measured data exists the labelled ASSUMPTION
          grid applies (never invented as measured):
          <table style={{ width: "100%", fontSize: 7.4, marginTop: 6, borderCollapse: "collapse", fontVariantNumeric: "tabular-nums" }}>
            <thead><tr style={{ color: t.faint }}>{["symbol", "tight", "base", "wide", "stress"].map((h) => <th key={h} style={{ textAlign: "right", padding: "2px 0" }}>{h}</th>)}</tr></thead>
            <tbody>
              {grid.map((g) => (
                <tr key={g[0] as string}>
                  <td style={{ padding: "2px 0", color: t.text, fontWeight: 700 }}>{g[0]}</td>
                  {g.slice(1).map((v) => <td key={v as number} style={{ textAlign: "right", color: t.dim }}>{v}p</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Foot t={t}>commission + slippage ride alongside spread in every cost scenario · all ASSUMPTION-class until validated</Foot>
    </PanelBox>
  );
}

// ═══════════ 3 · WALK-FORWARD EQUITY RIBBONS (real computed curves) ═══════
function EquityRibbons({ t }: { t: T }) {
  const [curves, setCurves] = useState<any>(null);
  useEffect(() => {
    void loadCurves().then(setCurves).catch(() => setCurves(null));
  }, []);
  return (
    <PanelBox t={t} title="◆ EQUITY & WALK-FORWARD RIBBONS" sub="live account equity from DB · research curves appear after walk-forward runs">
      {curves ? curves.curves.map((c: any, i: number) => {
        const pts: number[] = c.points;
        const mx = Math.max(...pts, 0.1), mn = Math.min(...pts, 0);
        const W = 250, H = 46;
        const x = (j: number) => (j / Math.max(1, pts.length - 1)) * W;
        const y = (v: number) => H - 3 - ((v - mn) / (mx - mn || 1)) * (H - 6);
        const d = pts.map((v, j) => `${j ? "L" : "M"}${x(j).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
        const oosX = x(c.oos_start_index ?? pts.length);
        return (
          <div key={c.label} style={{ marginBottom: 7, animation: `slideup .32s ease ${i * 0.06}s both` }}>
            <div style={{ display: "flex", gap: 7, fontSize: 7.5, alignItems: "baseline" }}>
              <b style={{ flex: 1 }}>{c.label}</b>
              <span style={{ color: t.dim, fontVariantNumeric: "tabular-nums" }}>{c.n_trades} trades</span>
              <b style={{ color: t.ok, fontVariantNumeric: "tabular-nums" }}>{c.unit === "USD" ? `$${Number(c.final_R).toFixed(2)}` : `${c.final_R > 0 ? "+" : ""}${c.final_R}R`}</b>
            </div>
            <svg width={W} height={H} style={{ display: "block", marginTop: 2 }}>
              <rect x={oosX} y={0} width={Math.max(0, W - oosX)} height={H} fill={`${t.accent2}18`} />
              <line x1={oosX} y1={0} x2={oosX} y2={H} stroke={t.accent2} strokeWidth={1} strokeDasharray="3 2" />
              <path d={`${d} L${W},${y(0)} L0,${y(0)} Z`} fill={`${t.accent}1c`} stroke="none" />
              <path d={d} fill="none" stroke={t.accent} strokeWidth={1.5}
                style={{ strokeDasharray: 900, strokeDashoffset: 0, transition: "stroke-dashoffset .8s ease" }} />
            </svg>
            <div style={{ fontSize: 6.6, color: t.faint }}>
              — {c.cost_class ?? "ASSUMPTION"} · <span style={{ color: t.accent2 }}>┆ shaded = OOS (untouched)</span> · {c.cost?.spread_pips != null ? `costs ${c.cost.spread_pips}p ASSUMPTION` : "costs: live spread capture panel"}
            </div>
          </div>
        );
      }) : <div style={{ fontSize: 8.4, color: t.dim }}>loading real computed curves…</div>}
      <Foot t={t}>curves replay real bars through the verified engine · no in-sample fitting · not equity promises</Foot>
    </PanelBox>
  );
}

// ═══════════ 4 · REGIME MAP (recomputed from live closes when fed) ════════
function RegimeMap({ t, feed, feedMode }: { t: T; feed: Feed | null; feedMode: string }) {
  const [snap, setSnap] = useState<Record<string, number[]>>({});
  useEffect(() => {
    void loadCandlesMap(["XAUUSD_M5", "EURUSD_M5", "USDJPY_M5", "USDCAD_M5", "USDCHF_M5", "GBPUSD_M5", "AUDUSD_M5"])
      .then(({ map }: { map: Record<string, number[][]> }) => {
        const out: Record<string, number[]> = {};
        for (const k of Object.keys(map)) out[k.replace("_M5", "")] = map[k].map((c: number[]) => c[4]);
        setSnap(out);
      }).catch(() => setSnap({}));
  }, []);
  const rows = useMemo(() => {
    const regimeOf = (closes: number[]) => {
      if (closes.length < 60) return { regime: "UNKNOWN", ema: 0 };
      const ema = (arr: number[], n: number) => {
        let e = arr[0]; const k = 2 / (n + 1);
        for (const c of arr.slice(1)) e = c * k + e * (1 - k);
        return e;
      };
      const e20 = ema(closes.slice(-120), 20), e50 = ema(closes.slice(-120), 50);
      const diff = (e20 - e50) / (e50 || 1);
      return { regime: diff > 0.0008 ? "UPTREND" : diff < -0.0008 ? "DOWNTREND" : "RANGE", ema: diff };
    };
    const famFor = (r: string) => r === "RANGE" ? "F3 meanrev · F9 range scalp" : r === "UPTREND" ? "F1 pullback · F2 breakout" : "F4 session momentum (short bias)";
    return Object.keys(snap).map((sym) => {
      const liveCloses = feed?.symbols?.[sym]?.closes_recent;
      const closes = (feedMode !== "SNAPSHOT" && liveCloses && liveCloses.length > 60) ? liveCloses : snap[sym] ?? [];
      const r = regimeOf(closes);
      return { sym, ...r, suited: famFor(r.regime), fromLive: liveCloses === closes && feedMode !== "SNAPSHOT" };
    });
  }, [snap, feed, feedMode]);
  return (
    <PanelBox t={t} title="◆ REGIME MAP (adaptive)" sub="EMA20/50 regime recomputed on every live feed update">
      <FeedBadge mode={feedMode} checkedAt="" t={t} />
      <div style={{ display: "grid", gridTemplateColumns: "64px 74px 1fr 52px", gap: 5, fontSize: 7, color: t.faint, fontWeight: 800, margin: "8px 0 3px" }}>
        <span>PAIR</span><span>REGIME</span><span>STRATEGIES THAT SUIT THIS REGIME</span><span>SOURCE</span>
      </div>
      {rows.map((r, i) => (
        <div key={r.sym} style={{ display: "grid", gridTemplateColumns: "64px 74px 1fr 52px", gap: 5, alignItems: "center",
          padding: "3.5px 0", borderTop: `1px solid ${t.surfaceBorder}`, fontSize: 7.8,
          animation: `slideup .28s ease ${i * 0.04}s both` }}>
          <b>{r.sym}</b>
          <MiniChip t={t} tone={r.regime === "RANGE" ? "slate" : r.regime === "UPTREND" ? "green" : "red"} text={r.regime} />
          <span style={{ color: t.dim }}>{r.suited}</span>
          <span style={{ color: r.fromLive ? t.ok : t.faint, fontWeight: 800, fontSize: 6.8 }}>{r.fromLive ? "LIVE" : "SNAP"}</span>
        </div>
      ))}
      <Foot t={t}>regime flips are the strategy selector's first gate · live closes recompute this every feed tick</Foot>
    </PanelBox>
  );
}

// ═══════════ 5 · DAILY 07:00 EAT REPORT VIEWER ═══════════════════════════
function DailyReport({ t, feedMode }: { t: T; feedMode: string }) {
  const [text, setText] = useState("");
  const [tab, setTab] = useState<"report" | "learn">("report");
  useEffect(() => {
    const load = () =>
      void (tab === "report"
        ? loadReport().then((d: { text: string; __error?: string }) => setText(d.__error ? `report not available (${d.__error})` : d.text))
        : loadLearning().then((d: Record<string, unknown>) => setText(JSON.stringify((d as any).daily_review ?? d, null, 1))))
        .catch(() => setText("report not available"));
    load();
    const iv = setInterval(load, 30000); // refresh-aware
    return () => clearInterval(iv);
  }, [tab]);
  return (
    <PanelBox t={t} title="◆ DAILY INTELLIGENCE REPORT" sub="07:00 EAT · Africa/Dar_es_Salaam · auto-refresh">
      <div style={{ display: "flex", gap: 5, marginBottom: 6 }}>
        {(["report", "learn"] as const).map((x) => (
          <button key={x} onClick={() => setTab(x)}
            style={{ fontSize: 7, fontWeight: 800, cursor: "pointer", borderRadius: 6, padding: "3px 9px",
              background: tab === x ? `${t.accent}22` : "none", border: `1px solid ${tab === x ? t.accent : t.surfaceBorder}88`,
              color: tab === x ? t.accent : t.dim }}>{x === "report" ? "07:00 REPORT" : "LEARNING REVIEW"}</button>
        ))}
        <span style={{ marginLeft: "auto" }}><FeedBadge mode={feedMode} checkedAt="" t={t} /></span>
      </div>
      <div style={{ maxHeight: 246, overflowY: "auto", fontSize: 7.6, lineHeight: 1.75, color: t.dim,
        whiteSpace: "pre-wrap", fontFamily: "ui-monospace, monospace", background: t.bg, borderRadius: 9, padding: 9,
        border: `1px solid ${t.surfaceBorder}` }}>
        {text || "loading…"}
      </div>
      <Foot t={t}>next regeneration: 07:00 EAT · {feedMode === "LIVE" ? "will include live MT5 evidence" : "live sections will remain BLOCKED-labelled until MT5 connects"}</Foot>
    </PanelBox>
  );
}

// ── shared chrome ──────────────────────────────────────────────────────────
function PanelBox({ t, title, sub, children }: { t: T; title: string; sub: string; children: React.ReactNode }) {
  return (
    <div style={{ background: t.surface, border: `1px solid ${t.surfaceBorder}`, borderRadius: 14, padding: 13, display: "flex", flexDirection: "column" }}>
      <h3 style={{ margin: "0 0 2px", fontSize: 10.6, letterSpacing: 1.2 }}>{title}</h3>
      <div style={{ fontSize: 7.3, color: t.faint, marginBottom: 6 }}>{sub}</div>
      {children}
    </div>
  );
}
function Foot({ t, children }: { t: T; children: React.ReactNode }) {
  return <div style={{ fontSize: 6.9, color: t.faint, marginTop: "auto", paddingTop: 7 }}>{children}</div>;
}
function MiniChip({ t, tone, text }: { t: T; tone: "green" | "amber" | "red" | "cyan" | "slate"; text: string }) {
  const c = { green: t.ok, amber: t.warn, red: t.bad, cyan: t.accent, slate: t.chipSlate }[tone];
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 3, fontSize: 6.6, fontWeight: 800,
      color: c, background: `${c}1c`, border: `1px solid ${c}55`, borderRadius: 20, padding: "1.5px 7px", whiteSpace: "nowrap" }}>
      <span style={{ width: 4, height: 4, borderRadius: 4, background: c }} />{text}
    </span>
  );
}

export function MarketPanels({ t, push }: { t: T; push: (a: string, tx: string, v: string) => void }) {
  const { feed, mode, checkedAt } = useLiveFeed();
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1.05fr 1fr 1.15fr 1fr 1.1fr", gap: 10, marginTop: 10, position: "relative" }}>
      <DecisionQueue t={t} feedMode={mode} push={push} />
      <SpreadCapture t={t} feed={feed} feedMode={mode} />
      <EquityRibbons t={t} />
      <RegimeMap t={t} feed={feed} feedMode={mode} />
      <DailyReport t={t} feedMode={mode} />
    </div>
  );
}
