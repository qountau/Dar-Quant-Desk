import React from "react";
import { useAgents, PIPELINE_STAGES, eventStage } from "../agents";
import { useMarket } from "../market";
import { Panel, Stat, StateChip, DataBadge, KV, Meter, SessionRing, CandleChart } from "../ui";
import { RISK } from "../risk";

/** REAL recorded research results (gold research ledger WU11–WU12).
 *  These are recorded outcomes of completed experiments — labelled RECORDED,
 *  never presented as live performance or as promises. */
const RESEARCH_RESULTS = [
  { name: "XAUUSD M15 breakout v1", pf: 1.047, trades: 15224, win: 55.6, verdict: "RECORDED", note: "favourable cost regime" },
  { name: "XAUUSD M15 breakout v2", pf: 1.0496, trades: 12116, win: 54.4, verdict: "RECORDED", note: "sweep costs: PF 1.023–1.073; final DD 43.1%" },
  { name: "GOLD M5 trend family", pf: 0, trades: 0, win: 0, verdict: "REJECTED", note: "trend_slow_exhaustion · ridge_exhaustion · stop_too_tight" },
  { name: "Threshold calibration", pf: 0, trades: 0, win: 0, verdict: "NOT_VERIFIED", note: "untrained defaults — honestly uncalibrated" },
];

const SEMANTICS = [
  { left: "Live event feed", right: "Live trading", ok: false },
  { left: "Broker-ready", right: "Gateway-authorized", ok: false },
  { left: "Healthy risk state", right: "Approved strategy", ok: false },
  { left: "Running engine", right: "Usable model", ok: false },
  { left: "PAPER_SIMULATION result", right: "Live result", ok: false },
  { left: "MODEL UNAVAILABLE", right: "AI decision", ok: false },
  { left: "Recorded playback", right: "Live agent activity", ok: false },
];

/** Nexus Quant Command Centre (flagship). */
export default function PrototypeC() {
  const instruments = useMarket((s) => s.instruments);
  const session = useMarket((s) => s.session);
  const liveStatus = useMarket((s) => s.liveStatus);
  const agents = useAgents((s) => s.agents);
  const events = useAgents((s) => s.events);
  const cursor = useAgents((s) => s.cursor);
  const maxStage = useAgents((s) => s.maxStageSeen);

  const feed = events.slice(Math.max(0, cursor - 7), cursor + 1).reverse();
  const eurusd = instruments["EURUSD"];
  const xau = instruments["XAUUSD"];
  const vol = (eurusd?.atrPercentile ?? 0.5 + (xau?.atrPercentile ?? 0.5)) / 2;

  // which stage fired on the CURRENT event (real transition)
  const currentEv = events[cursor];
  const currentStage = currentEv ? eventStage(currentEv) : -1;

  return (
    <div className="grid" style={{ gap: 12 }}>
      {/* ---- row 1: market conditions + session + regime + pipeline ---- */}
      <div className="grid g32" style={{ padding: 0 }}>
        <Panel title="DAILY MARKET CONDITIONS · REAL (animations bound to these)" glow={vol}
          right={
            <>
              <DataBadge cls="EXTERNAL_MARKET_DATA" label={liveStatus === "LIVE_FETCH_OK" ? "LIVE FEED" : "REAL SNAPSHOT"} />
              <DataBadge cls="DERIVED_FROM_MARKET_DATA" label="REGIME/ATR DERIVED" />
            </>
          }>
          <div className="stat-row">
            <Stat k="EAT clock" v={session.nowEAT} s={`${session.dayEAT} · Africa/Dar_es_Salaam`} cls="up" />
            <Stat k="Sessions live" v={session.active.join("+") || "off"} s="real FX structure" />
            <Stat k="Liquidity score" v={`${(session.liquidityScore * 100).toFixed(0)}%`} s="session overlap model" cls="up" />
            <Stat k="Composite volatility" v={`${(vol * 100).toFixed(0)}%`} s="ATR percentile — drives motion" />
          </div>
          <div className="stat-row" style={{ marginTop: 8 }}>
            {Object.values(instruments).slice(0, 7).map((i) => (
              <Stat key={i.name} k={i.name}
                v={i.last.toFixed(i.name === "USDJPY" ? 2 : i.name === "XAUUSD" ? 2 : 5)}
                s={<span className={i.changePct >= 0 ? "up" : "down"}>{i.changePct >= 0 ? "▲" : "▼"} {Math.abs(i.changePct).toFixed(3)}% · {i.regime}</span>}
              />
            ))}
          </div>
          <div style={{ marginTop: 10 }}>
            <div style={{ fontSize: 9.5, color: "var(--muted)", marginBottom: 5 }}>
              M5 REAL-BAR PLAYBACK — EURUSD (motion = real price action, not decoration)
            </div>
            {eurusd && <CandleChart bars={eurusd.bars} ema20={eurusd.ema20} ema50={eurusd.ema50} height={170} />}
          </div>
        </Panel>

        <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
          <Panel title="SESSION · EAT"><SessionRing session={session} /></Panel>
          <Panel title="XAUUSD GOLD DESK · RESEARCH ONLY">
            <DataBadge cls="EXTERNAL_MARKET_DATA" label="GC=F PROXY · REAL" />
            <div className="stat-row" style={{ marginTop: 8 }}>
              <Stat k="Last" v={xau?.last.toFixed(2) ?? "—"} s="real futures quote" />
              <Stat k="Regime" v={xau?.regime ?? "—"} s="derived" />
            </div>
            <KV k="Execution" v="DISABLED — unless separately approved" cls="down" />
            <KV k="Gold-specific research" v="M15 scalping scope (M1/M5/M15; H1 context)" />
          </Panel>
        </div>
      </div>

      {/* ---- row 2: 10-stage pipeline (real transitions) ---- */}
      <Panel title="10-STAGE PROMOTION PIPELINE · RECORDED TRANSITIONS ONLY"
        right={<>
          <span className="dbadge rec">RECORDED EVENT</span>
          {currentStage >= 0 && <span className="schip RUNNING">STAGE {currentStage + 1} FIRED: {currentEv?.kind}</span>}
        </>}>
        <div className="pipeline">
          {PIPELINE_STAGES.map((st, i) => (
            <div key={st} className={`stage ${i < maxStage ? "done" : ""} ${i === currentStage ? "active" : ""}`}>
              <div className="n">{String(i + 1).padStart(2, "0")}</div>
              <div className="t">{st}</div>
            </div>
          ))}
        </div>
        <div style={{ display: "flex", gap: 14, marginTop: 9, flexWrap: "wrap", fontSize: 9.5, color: "var(--muted)" }}>
          <span>• Research agent never reviews itself — INDEPENDENT_REVIEW (06) is responsibility F.</span>
          <span>• Failed experiments preserved with reasons (see REJECTED rows below).</span>
          <span>• Owner approval (10) is external — the system cannot self-approve.</span>
        </div>
      </Panel>

      {/* ---- row 3: research performance + intelligence feed + agents ---- */}
      <div className="grid g3" style={{ padding: 0 }}>
        <Panel title="RESEARCH PERFORMANCE · RECORDED RESULTS"
          right={<DataBadge cls="RECORDED_EVENT" label="gold research ledger" />}>
          {RESEARCH_RESULTS.map((r) => (
            <div key={r.name} style={{ marginBottom: 11 }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
                <b style={{ fontSize: 11 }}>{r.name}</b>
                <span className={`schip ${r.verdict === "RECORDED" ? "COMPLETED" : r.verdict === "REJECTED" ? "FAILED" : "WAITING"}`}>
                  {r.verdict}
                </span>
              </div>
              {r.pf > 0 && (
                <div style={{ display: "flex", gap: 12, marginTop: 4, fontFamily: "var(--mono)", fontSize: 10 }}>
                  <span>PF {r.pf.toFixed(3)}</span>
                  <span>{r.trades.toLocaleString()} trades</span>
                  <span>win {r.win}%</span>
                </div>
              )}
              {r.pf > 0 && (
                <div style={{ marginTop: 5 }}><Meter value={Math.min(1, (r.pf - 1) / 0.15)} /></div>
              )}
              <div style={{ fontSize: 9, color: "var(--muted)", marginTop: 4 }}>{r.note}</div>
            </div>
          ))}
          <div style={{ fontSize: 9, color: "var(--muted)", lineHeight: 1.6 }}>
            Honest status: live MT5 gold data = DATA_BLOCKED (owner constraint); threshold
            calibration = NOT VERIFIED. No live performance claims exist or are shown.
          </div>
        </Panel>

        <Panel title="INTELLIGENCE FEED · EVIDENCE PANELS"
          right={<span className="dbadge rec">PLAYBACK {cursor + 1}/{events.length}</span>}>
          <div className="feed" style={{ maxHeight: 380 }}>
            {feed.map((ev, i) => (
              <div key={`${ev.ts}-${i}`} className={`feed-item ${i === 0 ? "fresh" : ""}`}>
                <div className="meta">
                  <span>{String(ev.ts ?? "").slice(0, 16).replace("T", " ")}</span>
                  <span style={{ color: "var(--accent2)" }}>{ev.agent}</span>
                  <span>{ev.kind}</span>
                  <span style={{ color: ev.status === "BLOCKED" ? "var(--bad)" : "var(--good)" }}>{ev.status}</span>
                </div>
                <div className="msg">{ev.message}</div>
                <div className="evid">📎 {ev.evidence}</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="AGENT NETWORK · LIVE STATES (from recorded events)">
          <div className="agent-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
            {agents.map((a) => (
              <div key={a.id} className={`agent-card ${a.state === "RUNNING" ? "running" : ""}`}>
                <div className="role">{a.role}</div>
                <div className="nm" style={{ fontSize: 10.5 }}>{a.title}</div>
                <div style={{ marginTop: 5 }}><StateChip state={a.state} /></div>
                <div className="foot"><span>{a.eventsHandled} events</span></div>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 9, fontSize: 9, color: "var(--muted)", lineHeight: 1.6 }}>
            Node states: IDLE · QUEUED · RUNNING · WAITING · BLOCKED · DEGRADED · FAILED ·
            RETRYING · COMPLETED · DISABLED — each carries a reason. No busy animations
            without an event behind them.
          </div>
        </Panel>
      </div>

      {/* ---- row 4: state semantics education + safety ---- */}
      <div className="grid g2" style={{ padding: 0 }}>
        <Panel title="STATE SEMANTICS · WHAT THE UI DOES NOT CLAIM">
          <div className="semantics">
            {SEMANTICS.map((s) => (
              <div key={s.left} className="row">
                <span className="good">{s.left}</span>
                <span className="neq">≠</span>
                <span className="bad">{s.right}</span>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 9, fontSize: 9.5, color: "var(--muted)" }}>
            Every financial figure in this UI carries a source + data-class label.
            MODEL UNAVAILABLE states are rendered as system status, never as AI decisions.
            PAPER_SIMULATION is never displayed as live.
          </div>
        </Panel>

        <Panel title="SAFETY & GOVERNANCE · UNCHANGED MANDATE">
          <div className="stat-row">
            <Stat k="Risk / trade" v={`${RISK.riskPerTradePct}%`} cls="up" />
            <Stat k="Daily loss" v={`${RISK.dailyLossLimitPct}%`} cls="up" />
            <Stat k="Max DD" v={`${RISK.maxDrawdownPct}%`} cls="up" />
            <Stat k="Open risk" v={`${RISK.aggregateOpenRiskPct}%`} cls="up" />
          </div>
          <div style={{ marginTop: 10 }}>
            <KV k="Leverage / positions / entries" v={`≤${RISK.maxLeverage}x · ${RISK.maxSimultaneousPositions} · ${RISK.maxNewEntriesPerEATDay}/${RISK.maxNewEntriesPerInstrumentPerEATDay} per EAT day`} />
            <KV k="live_arming_enabled" v="false" cls="down" />
            <KV k="Broker mutations" v="DENY-ALL" cls="down" />
            <KV k="Auto-quarantine" v="never touches live positions or authorization" />
            <KV k="Daily report" v="07:00 EAT · consolidated intelligence" />
            <KV k="Frontend controls" v="cannot bypass backend authorization" />
          </div>
          <div style={{ marginTop: 9, fontSize: 9.5, color: "var(--muted)" }}>
            This view adds zero execution capability. It visualizes state only; all
            authorization remains server-side and unchanged.
          </div>
        </Panel>
      </div>
    </div>
  );
}
