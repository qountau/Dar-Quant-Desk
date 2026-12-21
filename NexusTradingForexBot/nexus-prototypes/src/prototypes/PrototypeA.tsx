import React from "react";
import { useAgents, eventStage, PIPELINE_STAGES } from "../agents";
import { useMarket } from "../market";
import { Panel, Stat, StateChip, DataBadge, KV, Meter } from "../ui";
import { RISK } from "../risk";

/** Autonomous Agent Mission Control.
 *  Agent network, handovers, per-agent workspaces, evidence feed.
 *  All motion derives from genuine recorded events + real market conditions. */
export default function PrototypeA() {
  const agents = useAgents((s) => s.agents);
  const events = useAgents((s) => s.events);
  const cursor = useAgents((s) => s.cursor);
  const maxStage = useAgents((s) => s.maxStageSeen);
  const session = useMarket((s) => s.session);
  const instruments = useMarket((s) => s.instruments);
  const feed = events.slice(Math.max(0, cursor - 11), cursor + 1).reverse();
  const active = agents.filter((a) => a.state === "RUNNING" || a.state === "BLOCKED");

  return (
    <div className="grid g32">
      {/* ---- left: mission state + agent workspaces ---- */}
      <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
        <Panel title="MISSION STATE · SELF-IMPROVEMENT LOOP (Phase A–E)" glow={session.liquidityScore}
          right={<DataBadge cls="RECORDED_EVENT" label="RECORDED PLAYBACK ≠ LIVE" />}>
          <div className="stat-row">
            <Stat k="Agents online" v={`${agents.length}/11`} s="reuse of existing roster — no duplicates" />
            <Stat k="Active work" v={active.length} cls={active.length ? "up" : "flat"} s="from recorded events" />
            <Stat k="Pipeline peak" v={`${Math.min(10, maxStage + 1)}/10`} s="promotion pipeline stages reached" />
            <Stat k="Session liquidity" v={`${(session.liquidityScore * 100).toFixed(0)}%`}
              s="real FX session overlap (EAT)" cls="up" />
          </div>
          <div style={{ marginTop: 12 }}>
            <div className="pipeline">
              {PIPELINE_STAGES.map((st, i) => (
                <div key={st} className={`stage ${i < maxStage ? "done" : ""} ${i === maxStage ? "active" : ""}`}>
                  <div className="n">STAGE {i + 1}</div>
                  <div className="t">{st}</div>
                </div>
              ))}
            </div>
            <div style={{ fontSize: 9.5, color: "var(--muted)", marginTop: 7 }}>
              Stage motion plays recorded transitions only (e.g. BACKTEST_COMPLETED → stage 3).
              No invented activity. Research agent is never a judge of its own work — stage 6
              (INDEPENDENT_REVIEW) is a separate responsibility (F).
            </div>
          </div>
        </Panel>

        <Panel title="AGENT WORKSPACES · MANDATE RESPONSIBILITIES A–K">
          <div className="agent-grid">
            {agents.map((a) => (
              <div key={a.id} className={`agent-card ${a.state === "RUNNING" ? "running" : ""}`}>
                <div className="role">{a.role}</div>
                <div className="nm">{a.title}</div>
                <div style={{ marginTop: 6 }}><StateChip state={a.state} /></div>
                <div className="why">{a.reason}</div>
                <div className="foot">
                  <span>events: {a.eventsHandled}</span>
                  <span>{String(a.lastKind ?? "").slice(0, 18)}</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      {/* ---- right: evidence activity feed + guardrails ---- */}
      <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
        <Panel title="ACTIVITY FEED · GENUINE RECORDED EVENTS"
          right={<span className="dbadge rec">PLAYBACK {cursor + 1}/{events.length}</span>}>
          <div className="feed">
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
            {feed.length === 0 && <div className="dbadge missing">NO EVENTS YET — PLAYBACK AT 0</div>}
          </div>
        </Panel>

        <Panel title="SAFETY ENVELOPE · READ-ONLY POSTURE">
          <KV k="Risk / trade" v={`${RISK.riskPerTradePct}%`} />
          <KV k="Daily loss limit" v={`${RISK.dailyLossLimitPct}%`} />
          <KV k="Max drawdown" v={`${RISK.maxDrawdownPct}%`} />
          <KV k="Aggregate open risk" v={`${RISK.aggregateOpenRiskPct}%`} />
          <KV k="Execution mode" v={RISK.executionMode} cls="up" />
          <KV k="Broker mutations" v={RISK.brokerMutations} cls="down" />
          <KV k="Auto-quarantine" v="never touches live positions/authorization" />
          <div style={{ marginTop: 10, fontSize: 10, color: "var(--muted)" }}>
            Healthy risk state ≠ approved strategy. Broker-ready ≠ gateway-authorized.
          </div>
        </Panel>

        <Panel title="MARKET-CONDITION LINK (real)">
          <KV k="EAT clock" v={session.nowEAT} />
          <KV k="Active sessions" v={session.active.join(" + ") || "off-session"} />
          <KV k="Research window intensity"
            v={<Meter value={session.liquidityScore} />} />
          <div style={{ fontSize: 9.5, color: "var(--muted)", marginTop: 8 }}>
            Research scheduling intensity follows real liquidity windows (London/NY overlap
            in EAT). Prices: {Object.values(instruments)[0]?.dataClass ?? "MISSING"}.
          </div>
        </Panel>
      </div>
    </div>
  );
}
