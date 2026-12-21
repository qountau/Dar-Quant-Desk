/**
 * FloorControls — OWNER CONTROLS on the Trade Desk.
 *  1) EXECUTION MODE switch: PAPER -> MT5 DEMO -> LIVE (mandate-gated arming)
 *  2) BACKTEST LAB: run real strategy backtests over real MT5 bars
 * Both panels are live-wired to /api/agents/... and show exact error states.
 */
import { useEffect, useState } from "react";
import { apiGet, apiPost } from "../lib/api";

type T = Record<string, string>;

const MODES = ["PAPER", "MT5_DEMO", "LIVE"] as const;

export function ExecutionModePanel({ t }: { t: T }) {
  const [state, setState] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = () =>
    apiGet("/api/agents/execution/mode").then((r: any) => {
      if (r.ok !== false && (r.checks || r.mode)) setState(r);
      else { setState(r); setErr(r.error ?? "UNKNOWN"); }
    }).catch(() => setErr("NETWORK_ERROR"));
  useEffect(() => { refresh(); const iv = setInterval(refresh, 8000); return () => clearInterval(iv); }, []);

  const switchTo = async (mode: string) => {
    setBusy(true); setErr(null);
    const body: any = { mode };
    if (mode === "LIVE") body.confirm_phrase = confirm;
    const fp = state?.checks && state.checks.fingerprint_approved === false;
    if (fp) body.approve_fingerprint = true;
    const r: any = await apiPost("/api/agents/execution/mode", body);
    setBusy(false);
    if (r.ok === false) setErr(`${r.error ?? "ERROR"}: ${r.detail ?? ""}`);
    if (r.action_required?.approve_fingerprint) setErr(`FINGERPRINT_NOT_APPROVED — fingerprint ${r.action_required.fingerprint} must be approved (press the mode again to approve & bind)`);
    refresh();
  };

  const mode = state?.mode ?? "PAPER";
  const c = state?.checks ?? {};
  const chip = (ok: boolean | undefined) => ok ? t.ok : t.warn;
  return (
    <div style={{ background: t.surface, border: `1px solid ${t.line}`, borderRadius: 10, padding: "10px 12px", animation: "slideup .3s ease both" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <b style={{ fontSize: 9.5, letterSpacing: 1 }}>◆ EXECUTION MODE</b>
        <span style={{ fontSize: 7.5, fontWeight: 800, color: mode === "LIVE" ? t.bad : mode === "MT5_DEMO" ? t.warn : t.ok,
          background: `${mode === "LIVE" ? t.bad : mode === "MT5_DEMO" ? t.warn : t.ok}1c`,
          border: `1px solid ${mode === "LIVE" ? t.bad : mode === "MT5_DEMO" ? t.warn : t.ok}55`,
          borderRadius: 12, padding: "2px 9px" }}>{mode}</span>
        <span style={{ flex: 1 }} />
        <button onClick={refresh} style={{ fontSize: 7, color: t.dim, background: "none", border: `1px solid ${t.line}`, borderRadius: 6, padding: "2px 7px", cursor: "pointer" }}>REFRESH</button>
      </div>
      <div style={{ display: "flex", gap: 6, marginBottom: 8 }}>
        {MODES.map((m) => (
          <button key={m} disabled={busy || m === mode} onClick={() => switchTo(m)}
            style={{ flex: 1, padding: "7px 4px", fontSize: 8, fontWeight: 800, letterSpacing: 0.6, cursor: "pointer",
              borderRadius: 8, border: `1px solid ${m === mode ? t.accent : t.line}`,
              background: m === "LIVE" ? `${t.bad}22` : m === "MT5_DEMO" ? `${t.warn}22` : `${t.ok}22`,
              color: m === mode ? t.accent : t.text, opacity: busy ? 0.5 : 1 }}>
            {m === "PAPER" ? "PAPER" : m === "MT5_DEMO" ? "MT5 DEMO" : "LIVE MARKETS"}
          </button>
        ))}
      </div>
      {mode !== "LIVE" && (
        <div style={{ display: "flex", gap: 6, marginBottom: 8 }}>
          <input value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder='type the exact arming phrase from your mandate'
            style={{ flex: 1, fontSize: 7.5, padding: "5px 8px", borderRadius: 6, border: `1px solid ${t.line}`, background: t.bg, color: t.text }} />
        </div>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 3, fontSize: 7, color: t.dim }}>
        {[
          ["MT5 gateway", c.gateway_connected ? String(c.gateway_source ?? "connected") : "NOT CONNECTED", c.gateway_connected],
          ["account type", String(c.account_type ?? "?"), c.gateway_connected],
          ["account fingerprint", c.fingerprint_approved ? `approved ${c.account_fingerprint ?? ""}` : (c.account_fingerprint ? `pending ${c.account_fingerprint}` : "—"), c.fingerprint_approved],
          ["runtime live flag", c.runtime_live_flag ? "ENABLED (owner-set)" : "disabled (owner must set)", c.runtime_live_flag],
        ].map(([label, val, ok]) => (
          <div key={String(label)} style={{ display: "flex", gap: 4, alignItems: "center" }}>
            <span style={{ width: 5, height: 5, borderRadius: 5, background: chip(ok as boolean | undefined) }} />
            <span>{label}: <b style={{ color: t.text }}>{val}</b></span>
          </div>
        ))}
      </div>
      {err && <div style={{ marginTop: 7, fontSize: 7.2, color: t.bad, fontWeight: 700 }}>{err}</div>}
      <div style={{ marginTop: 6, fontSize: 6.6, color: t.faint }}>
        mandate gates: local approval + account fingerprint + typed arming phrase + owner runtime flag · every transition audited · nothing arms itself
      </div>
    </div>
  );
}

const STRATS = ["F7_BREAKOUT_RETEST", "F4_SESSION_MOMENTUM", "F3_RANGE_FADE"];
const SYMS = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD"];

export function BacktestLabPanel({ t }: { t: T }) {
  const [sym, setSym] = useState("XAUUSD");
  const [strat, setStrat] = useState(STRATS[0]);
  const [bars, setBars] = useState(1000);
  const [res, setRes] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    apiGet("/api/agents/backtest/results").then((r: any) => {
      if (r.ok !== false && r.data?.backtests) setHistory(r.data.backtests);
    }).catch(() => undefined);
  }, [res]);

  const run = async () => {
    setBusy(true); setErr(null); setRes(null);
    const r: any = await apiPost("/api/agents/backtest/run", { symbol: sym, strategy: strat, bars });
    setBusy(false);
    if (r.ok === false) setErr(`${r.error ?? "ERROR"}: ${r.detail ?? ""}`);
    else setRes(r.data ?? r);
  };

  const sel = { fontSize: 7.5, padding: "4px 6px", borderRadius: 6, border: `1px solid ${t.line}`, background: t.bg, color: t.text };
  return (
    <div style={{ background: t.surface, border: `1px solid ${t.line}`, borderRadius: 10, padding: "10px 12px", animation: "slideup .36s ease both" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <b style={{ fontSize: 9.5, letterSpacing: 1 }}>◆ BACKTEST LAB · DO AGENTS HAVE AN EDGE?</b>
        <span style={{ flex: 1 }} />
        <span style={{ fontSize: 6.8, color: t.dim }}>real MT5 bars when connected</span>
      </div>
      <div style={{ display: "flex", gap: 6, marginBottom: 8 }}>
        <select value={sym} onChange={(e) => setSym(e.target.value)} style={sel}>
          {SYMS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={strat} onChange={(e) => setStrat(e.target.value)} style={{ ...sel, flex: 1 }}>
          {STRATS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <input type="number" value={bars} min={200} max={5000} step={100}
          onChange={(e) => setBars(Number(e.target.value))} style={{ ...sel, width: 70 }} />
        <button onClick={run} disabled={busy}
          style={{ fontSize: 8, fontWeight: 800, padding: "6px 14px", borderRadius: 8, cursor: "pointer",
            border: `1px solid ${t.accent}`, background: `${t.accent}22`, color: t.accent, opacity: busy ? 0.5 : 1 }}>
          {busy ? "RUNNING…" : "RUN BACKTEST"}
        </button>
      </div>
      {err && <div style={{ fontSize: 7.2, color: t.bad, fontWeight: 700, marginBottom: 6 }}>{err}</div>}
      {res && (
        <div style={{ marginBottom: 8 }}>
          <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 6 }}>
            <span style={{ fontSize: 7.5, fontWeight: 800, color: res.verdict === "REVIEWABLE_EDGE" ? t.ok : t.warn,
              background: `${res.verdict === "REVIEWABLE_EDGE" ? t.ok : t.warn}1c`,
              border: `1px solid ${res.verdict === "REVIEWABLE_EDGE" ? t.ok : t.warn}55`,
              borderRadius: 10, padding: "2px 9px" }}>{res.verdict}</span>
            <span style={{ fontSize: 7, color: t.dim }}>{res.symbol} · {res.strategy} · {res.bars} bars · source {res.source} · costs {res.cost?.class} {res.cost?.cost_pips}p</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
            {[["TRAIN (70%)", res.train], ["OOS (30% · untouched)", res.oos], ["FULL", res.full]].map(([label, s]: any) => (
              <div key={label} style={{ background: t.bg, border: `1px solid ${t.line}`, borderRadius: 8, padding: "7px 9px" }}>
                <div style={{ fontSize: 6.8, color: t.dim, marginBottom: 4, fontWeight: 700 }}>{label}</div>
                {s.trades === 0 ? <div style={{ fontSize: 7, color: t.faint }}>0 trades</div> : (
                  <div style={{ fontSize: 7.2, lineHeight: 1.7, fontVariantNumeric: "tabular-nums" }}>
                    <div>trades <b>{s.trades}</b> · win <b>{s.win_rate}%</b></div>
                    <div>PF <b style={{ color: (s.profit_factor ?? 0) >= 1 ? t.ok : t.bad }}>{s.profit_factor ?? "—"}</b> · expR <b style={{ color: (s.expectancy_R ?? 0) > 0 ? t.ok : t.bad }}>{s.expectancy_R}R</b></div>
                    <div>max DD <b>{s.max_dd_R}R</b></div>
                  </div>
                )}
              </div>
            ))}
          </div>
          {res.verdict_reasons?.length > 0 && (
            <div style={{ fontSize: 6.8, color: t.warn, marginTop: 5 }}>gate: {res.verdict_reasons.join(" · ")}</div>
          )}
          <div style={{ fontSize: 6.5, color: t.faint, marginTop: 4 }}>{res.disclaimer}</div>
        </div>
      )}
      {history.length > 0 && (
        <div style={{ fontSize: 6.8, color: t.dim }}>
          <b style={{ fontSize: 7 }}>RECENT RUNS:</b>{" "}
          {history.slice(0, 5).map((h: any) => (
            <span key={h.id} style={{ marginRight: 8, whiteSpace: "nowrap" }}>
              {h.symbol}/{String(h.strategy).replace(/_/g, " ").toLowerCase()} →{" "}
              <b style={{ color: h.verdict === "REVIEWABLE_EDGE" ? t.ok : t.warn }}>{h.verdict}</b>
              {" "}(OOS {h.oos?.trades ?? "?"}t)
            </span>
          ))}
        </div>
      )}
      <div style={{ marginTop: 6, fontSize: 6.6, color: t.faint }}>
        walk-forward split 70/30 · sample-size gate: OOS ≥ 30 trades · PF ≥ 1.25 · expR &gt; 0 → REVIEWABLE_EDGE · past results are never future edge
      </div>
    </div>
  );
}

export function FloorControls({ t }: { t: T }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "340px 1fr", gap: 10, marginBottom: 10 }}>
      <ExecutionModePanel t={t} />
      <BacktestLabPanel t={t} />
    </div>
  );
}
