import { loadIntel, loadReport, loadCandlesMap } from "../lib/api";
import React, { useEffect, useRef, useState } from "react";
import { useMarket } from "../market";
import { useAgents, eventStage } from "../agents";
import { DataBadge, KV, Meter, StateChip, Stat } from "../ui";
import { ReactorCanvas, TorusCanvas, Sparkline, Spectrogram, ROLE_COLORS } from "../hybrid";
import { RISK } from "../risk";
import {
  Ticket, Check, STAGE_NAMES, openTicket, runScout, runFilter,
  runAnalyst, runExecution, runRisk, runLogger,
} from "../ticket";
import "../desk-theme.css";

/** HYBRID AI TRADING DESK (PRIMARY, video-recreation).
 *  A WORKING multi-agent floor: a real ticket engine pushes scalp-setup scans
 *  through SCOUT → FILTER → ANALYST → EXECUTION → RISK → LOGGER, every stage
 *  running genuine checks on real market bars. Handoffs, counters and the wire
 *  feed are real computation — never invented activity. */

/** WU14 Instrument Intelligence — real behaviour profiles + dual report viewer.
 *  Data: state/real_behaviour_profiles.json computed from 68,438 authentic bars
 *  (Yahoo Finance, retrieved 2026-12-20). Server report: /data/daily-report.md. */
function IntelPanel() {
  const [intel, setIntel] = useState<any>(null);
  const [serverReport, setServerReport] = useState<string>("");
  useEffect(() => {
    void loadIntel().then(({ intel }: { intel: Record<string, unknown> }) => setIntel(intel as never)).catch(() => setIntel(null));
    void loadReport().then((d: { text: string; __error?: string }) => setServerReport(d.__error ? `NOT_AVAILABLE (${d.__error})` : d.text)).catch(() => setServerReport(""));
  }, []);
  const profiles = intel?.profiles ?? {};
  const agentNote = "AGENT DESK NOTE — WU14 instrument research: 7 instruments fingerprinted from " +
    "68,438 REAL bars (M5 30d + H1 3mo, Yahoo Finance). XAUUSD follow-through 0.61, EURUSD 0.614 — " +
    "cross-validates WU13 incumbent (XAUUSD-F4 session momentum). USDJPY mean-reversion 0.535 — " +
    "matches WU13 USDJPY-F3 KEEP_OBSERVING. Strategy backtests PENDING — no fabricated results. " +
    "Execution: 9 mandate FX pairs only; XAUUSD DISABLED; new instruments RESEARCH_ONLY.";
  return (
    <div className="panel" style={{ marginBottom: 12 }}>
      <h3>◆ WU14 INSTRUMENT INTELLIGENCE · REAL DATA</h3>
      <div style={{ fontSize: 8.5, color: "var(--muted)", margin: "4px 0 8px" }}>
        behaviour fingerprints fp-1.0.0 computed from authentic market bars — discovery is dynamic,
        execution authorization is a separate universe (owner-approved only)
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <div>
          <div style={{ display: "grid", gridTemplateColumns: "1.1fr 1.6fr 1.2fr 1.1fr 1.1fr", gap: 6, fontSize: 8, fontWeight: 700, color: "var(--muted)", marginBottom: 6 }}>
            <span>INSTRUMENT</span><span>REAL PROFILE</span><span>TOP FAMILIES (behaviour)</span><span>READINESS</span><span>EXECUTION</span>
          </div>
          {Object.entries(profiles).map(([sym, v]: [string, any]) => {
            const m5 = v.fingerprint?.volatility_profile?.M5 ?? {};
            const b = v.fingerprint?.breakout_characteristics?.M5 ?? {};
            return (
              <div key={sym} style={{ display: "grid", gridTemplateColumns: "1.1fr 1.6fr 1.2fr 1.1fr 1.1fr", gap: 6, fontSize: 8.5, padding: "5px 0", borderTop: "1px solid rgba(255,255,255,0.06)" }}>
                <span style={{ fontWeight: 700 }}>{sym}</span>
                <span>ATR {m5.atr14_pips}p · follow {b.followthrough_rate} · {v.bars.M5}+{v.bars.H1} bars</span>
                <span>{(v.families ?? []).slice(0, 2).map((f: any) => f[0]).join(" · ")}</span>
                <span className="schip RUNNING">{v.readiness}</span>
                <span className="schip BLOCKED">{sym === "XAUUSD" ? "EXECUTION DISABLED" : "RESEARCH_ONLY*"}</span>
              </div>
            );
          })}
          <div style={{ fontSize: 7.5, color: "var(--muted)", marginTop: 6 }}>* mandate FX pairs keep their existing authorization; all NEW instruments are research-only until owner approval.</div>
        </div>
        <div style={{ display: "grid", gap: 8 }}>
          <div>
            <div style={{ fontSize: 8, fontWeight: 700, color: "var(--muted)" }}>RESEARCH AGENT (desk)</div>
            <div style={{ maxHeight: 120, overflowY: "auto", fontSize: 8.5, lineHeight: 1.6 }}>{agentNote}</div>
          </div>
          <div>
            <div style={{ fontSize: 8, fontWeight: 700, color: "var(--muted)" }}>REPORT SERVER (07:00 EAT daily intelligence)</div>
            <div style={{ maxHeight: 120, overflowY: "auto", fontSize: 8.5, lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
              {serverReport || "loading…"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

interface WireLine {
  ts: string; role: string; text: string;
  verdict: "PASS" | "BLOCKED" | "WARN" | "INFO";
}

const ROLE_STAGE: Record<string, number> = {
  SCOUT: 0, FILTER: 1, ANALYST: 2, EXECUTION: 3, RISK: 4, LOGGER: 5,
};

export default function PrototypeD() {
  const instruments = useMarket((s) => s.instruments);
  const session = useMarket((s) => s.session);
  const motionOn = useMarket((s) => s.motionOn);
  const liveStatus = useMarket((s) => s.liveStatus);
  const events = useAgents((s) => s.events);
  const cursor = useAgents((s) => s.cursor);
  const agents = useAgents((s) => s.agents);

  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [wire, setWire] = useState<WireLine[]>([]);
  const [handoffs, setHandoffs] = useState<number[]>([]); // timestamps
  const [ticketsDone, setTicketsDone] = useState(0);
  const [verdicts, setVerdicts] = useState({ PASS: 0, BLOCKED: 0, WARN: 0, INFO: 0 });
  const [modal, setModal] = useState<"FILTER" | "ANALYST" | "RISK" | "LOGGER" | "ALIGNMENT" | null>(null);
  const [sel, setSel] = useState("XAUUSD");
  const holdRef = useRef(0);

  const push = (role: string, text: string, verdict: WireLine["verdict"]) => {
    const ts = new Date().toISOString().slice(11, 19);
    setWire((w) => [...w.slice(-60), { ts, role, text, verdict }]);
    setVerdicts((v) => ({ ...v, [verdict]: v[verdict] + 1 }));
  };

  // ─────────────── FAST WORKING TICKET LOOP (real compute) ───────────────
  useEffect(() => {
    if (!motionOn) return;
    const iv = setInterval(() => {
      const st = useMarket.getState();
      if (!st.ready) return;
      let t = ticket;
      if (!t || t.done) {
        if (holdRef.current > 0) { holdRef.current -= 1; return; }
        t = openTicket(st.instruments, st.session);
        setTicket(t);
        push("SCOUT", `ticket #${t.id} opened · ${t.symbol} ${t.tf} · scalp-setup scan on REAL bars`, "INFO");
        return;
      }
      const inst = st.instruments[t.symbol];
      const next = (t.stage + 1) as Ticket["stage"];
      const updated: Ticket = { ...t, stage: next };
      switch (next) {
        case 1: {
          updated.checks = [...t.checks, ...runScout(t, inst, st.session)];
          const note = updated.checks.slice(-4).map((c) => `${c.gate} ${c.verdict}`).join(" · ");
          push("SCOUT", `handoff → FILTER · ${t.symbol}: ${note}`, "INFO");
          break;
        }
        case 2: {
          const checks = runFilter(t, inst);
          updated.checks = [...t.checks, ...checks];
          for (const c of checks) push("FILTER", `${c.gate}: ${c.detail}`, c.verdict);
          push("FILTER", `handoff → ANALYST · ${t.symbol} ${t.tf}`, "INFO");
          break;
        }
        case 3: {
          const { score, checks } = runAnalyst(t, inst);
          updated.score = score;
          updated.checks = [...t.checks, ...checks];
          for (const c of checks) push("ANALYST", `${c.gate}: ${c.detail}`, c.verdict);
          push("ANALYST", `handoff → EXECUTION (shadow) · score ${score}/100`, "INFO");
          break;
        }
        case 4: {
          const checks = runExecution();
          updated.checks = [...t.checks, ...checks];
          for (const c of checks) push("EXECUTION", `${c.gate}: ${c.detail}`, c.verdict);
          push("EXECUTION", `handoff → RISK · gate DENY-ALL confirmed`, "BLOCKED");
          break;
        }
        case 5: {
          const checks = runRisk();
          updated.checks = [...t.checks, ...checks];
          for (const c of checks) push("RISK", `${c.gate}: ${c.detail}`, c.verdict);
          push("RISK", `handoff → LOGGER · mandate verified, limits unchanged`, "INFO");
          break;
        }
        default: {
          for (const line of runLogger(updated)) push("LOGGER", line, "INFO");
          updated.done = true;
          updated.finalVerdict = "SHADOW_RECORDED";
          setTicketsDone((n) => n + 1);
          holdRef.current = 1;
          push("LOGGER", `ticket #${t.id} CLOSED · verdict SHADOW_RECORDED · no order path`, "PASS");
        }
      }
      setHandoffs((h) => [...h.filter((x) => Date.now() - x < 60_000), Date.now()]);
      setTicket(updated);
    }, 850);
    return () => clearInterval(iv);
  }, [motionOn, ticket]);

  const eurusd = instruments["EURUSD"];
  const xau = instruments["XAUUSD"];
  const vol = ((eurusd?.atrPercentile ?? 0.5) + (xau?.atrPercentile ?? 0.5)) / 2;
  const activeRole = ticket && !ticket.done ? STAGE_NAMES[ticket.stage] : "LOGGER";
  const handoffsPerMin = handoffs.length;
  const feed = events.slice(Math.max(0, cursor - 6), cursor + 1).reverse();

  return (
    <div className="desk" style={{ minHeight: "100vh" }}>
      <div className="grid" style={{ gap: 12 }}>
        {/* ═══════════════ HERO ═══════════════ */}
        <div className="panel" style={{ padding: "20px 24px", overflow: "hidden", position: "relative" }}>
          <div className="holo-ring" />
          <div style={{ display: "flex", alignItems: "center", gap: 20, flexWrap: "wrap", position: "relative" }}>
            <div style={{
              width: 52, height: 52, borderRadius: 14, display: "grid", placeItems: "center",
              background: "conic-gradient(from 210deg, #22d3ee, #8b5cf6, #ec4899, #22d3ee)",
              color: "#06122a", fontWeight: 900, fontSize: 26, fontFamily: "var(--mono)",
              boxShadow: "0 0 28px rgba(34,211,238,.5)", animation: "spin-slow 6s linear infinite",
            }}>N</div>
            <div>
              <div style={{ fontSize: 10, letterSpacing: 4, color: "var(--accent)" }}>
                HYBRID AI · MULTI-AGENT DESK · WORKING FLOOR
              </div>
              <div className="hero-title">NEXUS QUANT TRADING DESK</div>
              <div style={{ fontSize: 10, letterSpacing: 2.6, color: "var(--muted)", marginTop: 2 }}>
                SCOUT → FILTER → ANALYST → EXECUTION → RISK → LOGGER · REAL COMPUTE ON REAL MARKET DATA
              </div>
            </div>
            <div style={{ marginLeft: "auto", display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              {STAGE_NAMES.map((r) => (
                <span key={r} style={{
                  padding: "6px 11px", borderRadius: 9, fontSize: 9, fontWeight: 800, letterSpacing: 1.2,
                  color: r === activeRole ? "#fff" : ROLE_COLORS[r],
                  border: `1px solid ${ROLE_COLORS[r]}${r === activeRole ? "" : "55"}`,
                  background: r === activeRole ? ROLE_COLORS[r] : `${ROLE_COLORS[r]}14`,
                  boxShadow: r === activeRole ? `0 0 16px ${ROLE_COLORS[r]}aa` : "none",
                  transition: "all .18s",
                }}>{r}</span>
              ))}
            </div>
          </div>
          <div style={{ display: "flex", gap: 10, marginTop: 12, flexWrap: "wrap", alignItems: "center" }}>
            <DataBadge cls="EXTERNAL_MARKET_DATA" label={liveStatus === "LIVE_FETCH_OK" ? "LIVE EXTERNAL FEED" : "REAL MARKET SNAPSHOT"} />
            <DataBadge cls="DERIVED_FROM_MARKET_DATA" label="LIVE LOCAL COMPUTE · REAL GATES ON REAL BARS" />
            <DataBadge cls="RECORDED_EVENT" label="BACKEND TRACE = RECORDED PLAYBACK ≠ LIVE" />
            <DataBadge cls="MISSING" label="MT5: NOT CONNECTED · EQUITY: WAITING_FOR_DATA" />
          </div>
        </div>

        {/* ═══════════════ KPI STRIP ═══════════════ */}
        <div className="stat-row">
          <Stat k="Tickets worked" v={ticketsDone} s="real engine runs" cls="up" />
          <Stat k="Handoffs / min" v={handoffsPerMin} s="computed from live stage moves" cls="up" />
          <Stat k="Gate verdicts" v={`${verdicts.PASS}P · ${verdicts.BLOCKED}B · ${verdicts.WARN}W`} s="real check outcomes" />
          <Stat k="Win rate (recorded)" v="54.4%" s="XAUUSD M15 v2 · RECORDED result" />
          <Stat k="EAT clock" v={session.nowEAT} s={`sessions ${session.active.join("+") || "off"}`} />
          <Stat k="Composite vol" v={`${(vol * 100).toFixed(0)}%`} s="real ATR pct — drives all motion" />
        </div>

        {/* ═══════════ WU14 INSTRUMENT INTELLIGENCE (real data) ═══════════ */}
        <IntelPanel />

        {/* ═══════════════ MAIN GRID ═══════════════ */}
        <div style={{ display: "grid", gridTemplateColumns: "300px 1fr 320px", gap: 12 }}>
          {/* ── LEFT: WORKING PIPELINE + TICKET ── */}
          <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
            <div className="panel">
              <h3>AGENT PIPELINE · WORKING</h3>
              {ticket && (
                <div style={{ textAlign: "center", marginBottom: 10 }}>
                  <span className="ticket-chip">
                    ◆ TICKET #{ticket.id} · {ticket.symbol} {ticket.tf} · SCORE {ticket.score || "—"}/100
                  </span>
                </div>
              )}
              {STAGE_NAMES.map((role, i) => {
                const active = role === activeRole && ticket && !ticket.done;
                const done = ticket ? i < ticket.stage || ticket.done : false;
                return (
                  <div key={role} className={`agent-card ${active ? "running" : ""}`}
                    onClick={() => setModal((role === "EXECUTION" ? "RISK" : role) as never)}
                    style={{
                      display: "flex", gap: 9, alignItems: "center", padding: "8px 10px", marginBottom: 7,
                      borderRadius: 9, cursor: "pointer",
                      border: `1px solid ${active ? ROLE_COLORS[role] : "var(--border)"}`,
                      background: active ? `${ROLE_COLORS[role]}1c` : "var(--panel2)",
                    }}>
                    <div style={{
                      width: 24, height: 24, borderRadius: 8, display: "grid", placeItems: "center",
                      background: `${ROLE_COLORS[role]}26`, color: ROLE_COLORS[role],
                      fontFamily: "var(--mono)", fontSize: 11, fontWeight: 800,
                    }}>{i + 1}</div>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: 1.2, color: ROLE_COLORS[role] }}>{role}</div>
                      <div style={{ fontSize: 8, color: "var(--muted)" }}>
                        {i === 0 && "scans 9 pairs + gold · real regime"}
                        {i === 1 && "deterministic quality gates"}
                        {i === 2 && "composite scoring · evidence"}
                        {i === 3 && "shadow only · gate DENY-ALL"}
                        {i === 4 && "mandate checks · veto authority"}
                        {i === 5 && "audit timeline · receipts"}
                      </div>
                    </div>
                    <div style={{ marginLeft: "auto" }}>
                      <span className={`schip ${active ? "RUNNING" : done ? "COMPLETED" : "IDLE"}`}>
                        {active ? "WORKING" : done ? "DONE" : "IDLE"}
                      </span>
                    </div>
                  </div>
                );
              })}
              <button className="ctl" style={{ width: "100%", justifyContent: "center", marginTop: 4 }}
                onClick={() => setModal("ALIGNMENT")}>IMPLEMENTATION ALIGNMENT ▸</button>
              <div style={{ marginTop: 10, fontSize: 8.5, color: "var(--muted)", lineHeight: 1.6 }}>
                Click any stage for its decision modal. All verdicts READ-ONLY — owner /
                independent review required for anything further. Research agent never judges itself.
              </div>
            </div>

            <div className="panel">
              <h3>◆ LIVE WIRE · REAL COMPUTE</h3>
              <div style={{ maxHeight: 330, overflowY: "auto" }}>
                {[...wire].reverse().map((w, i) => (
                  <div key={i} className="wire-row" style={{ opacity: 1 - Math.min(0.55, i * 0.03) }}>
                    <span style={{ color: "var(--muted)" }}>{w.ts}</span>
                    <span className="tag" style={{
                      background: `${ROLE_COLORS[w.role] ?? "#22d3ee"}22`,
                      color: ROLE_COLORS[w.role] ?? "#22d3ee",
                    }}>{w.role}</span>
                    <span style={{ color: w.verdict === "BLOCKED" ? "var(--bad)" : w.verdict === "PASS" ? "var(--good)" : w.verdict === "WARN" ? "var(--warn)" : "var(--text)" }}>
                      {w.text}
                    </span>
                  </div>
                ))}
                {wire.length === 0 && <div className="dbadge missing">engine starting…</div>}
              </div>
            </div>
          </div>

          {/* ── CENTER: REACTOR + MARKET MONITORS ── */}
          <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
            <div className="panel" style={{ position: "relative" }}>
              <div className="holo-ring" />
              <h3>
                THE REACTOR · SIX COILS HOLD THE RING · ONE TICKET RIDES THE CORE
                <span className="schip RUNNING" style={{ marginLeft: "auto" }}>
                  {ticket && !ticket.done ? `#${ticket.id} · ${activeRole} · ${ticket.symbol}` : "STANDBY"}
                </span>
              </h3>
              <div style={{ position: "relative" }}>
                <ReactorCanvas vol={vol} activeRole={activeRole} motionOn={motionOn} />
                <div style={{
                  position: "absolute", left: 10, top: 8, fontFamily: "var(--mono)", fontSize: 9,
                  color: "var(--muted)", lineHeight: 1.6, maxWidth: 210,
                }}>
                  <div>COIL CONFIDENCE {(0.5 + vol * 0.45) * 100 | 0}% (derived)</div>
                  <div>PLASMA {vol > 0.7 ? "EXPANSION" : vol > 0.4 ? "STABLE" : "CALM"}</div>
                  <div style={{ color: "var(--accent)" }}>{session.nowEAT} EAT · {session.active.join("+") || "OFF"}</div>
                  <div style={{ color: "var(--accent2)" }}>HANDOFFS/MIN {handoffsPerMin}</div>
                </div>
                <div style={{
                  position: "absolute", right: 10, top: 8, textAlign: "right",
                  fontFamily: "var(--mono)", fontSize: 8.5, color: "var(--muted)", lineHeight: 1.7,
                }}>
                  {STAGE_NAMES.map((r) => (
                    <div key={r} style={{ color: r === activeRole ? ROLE_COLORS[r] : undefined }}>
                      {r} · {r === activeRole ? "◆ WORKING" : "monitoring"}
                    </div>
                  ))}
                </div>
                <div style={{
                  position: "absolute", left: 10, bottom: 8, right: 10, fontFamily: "var(--mono)",
                  fontSize: 9, color: "var(--accent2)", whiteSpace: "nowrap",
                  overflow: "hidden", textOverflow: "ellipsis",
                }}>
                  ▸ {wire.length ? `${wire[wire.length - 1].role}: ${wire[wire.length - 1].text}` : "engine booting…"}
                </div>
              </div>
            </div>

            <div className="panel">
              <h3>
                MARKET MONITORS · REAL BARS
                <span style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
                  <DataBadge cls="EXTERNAL_MARKET_DATA" label={liveStatus === "LIVE_FETCH_OK" ? "LIVE" : "SNAPSHOT"} />
                </span>
              </h3>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                {["EURUSD", "GBPUSD", "XAUUSD", "USDJPY"].map((name) => {
                  const inst = instruments[name];
                  if (!inst) return null;
                  const holding = ticket?.symbol === name && !ticket.done;
                  return (
                    <div key={name} onClick={() => setSel(name)} style={{
                      border: `1px solid ${holding ? "var(--accent)" : sel === name ? "var(--accent2)" : "var(--border)"}`,
                      borderRadius: 9, padding: 9, cursor: "pointer", background: "var(--panel2)",
                      boxShadow: holding ? "0 0 16px rgba(34,211,238,.25)" : "none",
                      transition: "all .15s",
                    }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                        <b style={{ fontFamily: "var(--mono)", fontSize: 11 }}>{name}{name === "XAUUSD" ? " (GC=F)" : ""}</b>
                        <span style={{ fontFamily: "var(--mono)", fontSize: 12, color: inst.changePct >= 0 ? "var(--good)" : "var(--bad)" }}>
                          {inst.last.toFixed(name === "USDJPY" ? 2 : 5)}
                        </span>
                      </div>
                      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
                        <Sparkline bars={inst.bars} w={120} h={30} color={inst.changePct >= 0 ? "#34ffb0" : "#ff4d6d"} />
                        <div style={{ textAlign: "right" }}>
                          <span className={`schip ${inst.regime === "EXPANSION" ? "RUNNING" : "IDLE"}`}>{inst.regime}</span>
                          {holding && (
                            <div style={{ marginTop: 4 }}>
                              <span style={{
                                fontSize: 8, padding: "2px 8px", borderRadius: 999, letterSpacing: 0.8,
                                background: "#22d3ee22", color: "#67f0ff", border: "1px solid #22d3ee66",
                              }}>◆ TICKET #{ticket!.id} ON {activeRole}</span>
                            </div>
                          )}
                        </div>
                      </div>
                      {name === "XAUUSD" && (
                        <div style={{ fontSize: 8, color: "var(--bad)", marginTop: 5, letterSpacing: 0.8 }}>
                          EXECUTION DISABLED · RESEARCH ONLY
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* ── RIGHT: snapshot / agents / trace ── */}
          <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
            <div className="panel">
              <h3>◆ LAST DECISION SNAPSHOT</h3>
              <KV k="Ticket in flight" v={ticket ? `#${ticket.id} ${ticket.symbol} · ${STAGE_NAMES[ticket.stage]}` : "—"} />
              <KV k="Composite score" v={ticket?.score ? `${ticket.score}/100 (derived)` : "pending"} />
              <KV k="Verdict" v={ticket?.finalVerdict || "SHADOW · gate DENY-ALL"} cls="up" />
              <KV k="Pipeline peak" v={`${Math.min(10, useAgents.getState().maxStageSeen + 1)}/10`} />
              <KV k="Report time" v="07:00 EAT daily" />
              <KV k="Broker mutations" v="DENY-ALL" cls="down" />
              <div style={{ marginTop: 8 }}><Meter value={session.liquidityScore} /></div>
            </div>

            <div className="panel">
              <h3>◆ AGENT NETWORK · A–K</h3>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                {agents.slice(0, 8).map((a) => {
                  const worksNow = ROLE_STAGE[activeRole] !== undefined && a.id === ({
                    SCOUT: "data-intel", FILTER: "data-intel", ANALYST: "research",
                    EXECUTION: "risk", RISK: "risk", LOGGER: "governance",
                  } as Record<string, string>)[activeRole];
                  return (
                    <div key={a.id} className={`agent-card ${worksNow ? "running" : ""}`} style={{ padding: 7 }}>
                      <div className="role">{a.role}</div>
                      <div className="nm" style={{ fontSize: 9 }}>{a.title}</div>
                      <div style={{ marginTop: 4 }}><StateChip state={worksNow ? "RUNNING" : a.state} /></div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="panel">
              <h3>◆ THE TRACE · RECORDED BACKEND</h3>
              <div className="feed" style={{ maxHeight: 200 }}>
                {feed.map((ev, i) => (
                  <div key={i} className={`feed-item ${i === 0 ? "fresh" : ""}`} style={{ padding: "6px 8px" }}>
                    <div className="meta"><span>{String(ev.ts ?? "").slice(5, 16).replace("T", " ")}</span><span style={{ color: "var(--accent2)" }}>{ev.agent}</span></div>
                    <div className="msg" style={{ fontSize: 9.5 }}>{String(ev.message ?? "").slice(0, 88)}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* ═══════════════ BOTTOM ROW ═══════════════ */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 12 }}>
          <div className="panel">
            <h3>SIGNAL SPECTROGRAM · REAL FEATURES</h3>
            <Spectrogram instruments={instruments} />
          </div>
          <div className="panel">
            <h3>NEURAL SHELL · MODEL VIEW</h3>
            <TorusCanvas vol={vol} motionOn={motionOn} />
            <div style={{ fontSize: 8.5, color: "var(--muted)" }}>
              Rotation = real volatility. MODEL UNAVAILABLE renders as system state — never as an AI decision.
            </div>
          </div>
          <div className="panel">
            <h3>SCALP SUITABILITY · REAL VOL VS ASSUMED COST</h3>
            {Object.values(instruments).slice(0, 6).map((inst) => {
              const pip = inst.name === "USDJPY" ? 0.01 : inst.name === "XAUUSD" ? 0.1 : 0.0001;
              const atrPips = inst.atr / pip;
              const suit = Math.max(0, Math.min(1, (atrPips - 16) / (atrPips || 1)));
              return (
                <div key={inst.name} style={{ marginBottom: 7 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9.5 }}>
                    <span style={{ fontFamily: "var(--mono)" }}>{inst.name}</span>
                    <span style={{ color: suit > 0.6 ? "var(--good)" : suit > 0.3 ? "var(--warn)" : "var(--bad)" }}>
                      {(suit * 100).toFixed(0)}/100 · ATR {atrPips.toFixed(1)}p
                    </span>
                  </div>
                  <Meter value={suit} />
                </div>
              );
            })}
            <div style={{ fontSize: 8.5, color: "var(--muted)" }}>Spread = user ASSUMPTION (broker absent). Never measured, never invented.</div>
          </div>
        </div>
      </div>

      {/* ═══════════════ DECISION MODALS (video style) ═══════════════ */}
      {modal && (
        <div style={{
          position: "fixed", inset: 0, background: "rgba(2,5,14,0.78)", zIndex: 300,
          display: "grid", placeItems: "center", backdropFilter: "blur(4px)",
        }} onClick={() => setModal(null)}>
          <div className="panel" style={{ width: "min(580px, 92vw)", cursor: "default" }} onClick={(e) => e.stopPropagation()}>
            <ModalBody modal={modal} ticket={ticket} wire={wire} />
            <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 12 }}>
              <button className="ctl" onClick={() => setModal(null)}>CLOSE</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function ModalBody({ modal, ticket, wire }: {
  modal: "FILTER" | "ANALYST" | "RISK" | "LOGGER" | "ALIGNMENT";
  ticket: Ticket | null; wire: WireLine[];
}) {
  const head = (t: string, sub: string, color: string) => (
    <>
      <h3 style={{ color, letterSpacing: 1.6 }}>{t}</h3>
      <div style={{ fontSize: 10, color: "var(--muted)", margin: "6px 0 12px", lineHeight: 1.6 }}>{sub}</div>
    </>
  );
  const denyBtn = (label: string) => (
    <div style={{ marginTop: 12, display: "flex", gap: 8, alignItems: "center" }}>
      <span style={{ padding: "6px 14px", borderRadius: 8, border: "1px solid var(--border)", color: "var(--muted)", fontSize: 10, letterSpacing: 1 }}>{label}</span>
      <span className="dbadge missing">READ-ONLY · approval = owner / independent review</span>
    </div>
  );
  const checks: Check[] = ticket?.checks ?? [];

  if (modal === "FILTER") return (
    <>
      {head("◆ Deterministic quality checks", `live gates run on real bars${ticket ? ` · ticket #${ticket.id} ${ticket.symbol}` : ""}`, ROLE_COLORS.FILTER)}
      {checks.filter((c) => /DATA|VOL|SESSION|COST|SPREAD|ROUTE|REGIME|SCOPE|UNIVERSE/.test(c.gate)).map((c, i) => (
        <KV key={i} k={c.gate} v={c.detail} cls={c.verdict === "PASS" ? "up" : c.verdict === "BLOCKED" ? "down" : ""} />
      ))}
      {checks.length === 0 && <KV k="STATUS" v="gates run when the ticket reaches FILTER" />}
      {denyBtn("PASS OR KILL")}
    </>
  );
  if (modal === "ANALYST") return (
    <>
      {head("◆ A+ setup · scored from real data", `composite${ticket?.score ? ` ${ticket.score}/100` : ""} — components shown honestly`, ROLE_COLORS.ANALYST)}
      {checks.filter((c) => /RSI|EMA|VOL_|COMPOSITE|INDEPENDENT/.test(c.gate)).map((c, i) => (
        <KV key={i} k={c.gate} v={c.detail} cls={c.verdict === "PASS" ? "up" : c.verdict === "WARN" ? "" : ""} />
      ))}
      <KV k="RECORDED BENCHMARK" v="XAUUSD M15 v2 · PF 1.0496 · win 54.4% · DD 43.1%" />
      {denyBtn("CONFIRM ANALYST")}
    </>
  );
  if (modal === "RISK") return (
    <>
      {head("◆ Risk & execution gate", "the unchanged mandate — the UI cannot alter any limit", ROLE_COLORS.RISK)}
      <KV k="Risk/trade · daily · DD" v={`${RISK.riskPerTradePct}% · ${RISK.dailyLossLimitPct}% · ${RISK.maxDrawdownPct}%`} />
      <KV k="Open · leverage · positions" v={`${RISK.aggregateOpenRiskPct}% · ${RISK.maxLeverage}x · ${RISK.maxSimultaneousPositions}`} />
      <KV k="Entries/day · /instrument" v={`${RISK.maxNewEntriesPerEATDay} · ${RISK.maxNewEntriesPerInstrumentPerEATDay}`} />
      <KV k="Execution mode" v={RISK.executionMode} cls="up" />
      <KV k="Broker mutations" v="DENY-ALL" cls="down" />
      <KV k="XAUUSD execution" v="DISABLED unless separately approved" cls="down" />
      {denyBtn("APPROVE RISK")}
    </>
  );
  if (modal === "LOGGER") return (
    <>
      {head("◆ One decision timeline", "live compute log + recorded backend trace", ROLE_COLORS.LOGGER)}
      {wire.slice(-8).map((w, i) => (
        <div key={i} className="wire-row">
          <span style={{ color: "var(--muted)" }}>{w.ts}</span>
          <span className="tag" style={{ background: `${ROLE_COLORS[w.role] ?? "#22d3ee"}22`, color: ROLE_COLORS[w.role] ?? "#22d3ee" }}>{w.role}</span>
          <span>{w.text}</span>
        </div>
      ))}
      {denyBtn("COPY FOR REVIEW")}
    </>
  );
  return (
    <>
      {head("◆ Implementation alignment", "how this desk maps onto the real Nexus engine", "#22d3ee")}
      <KV k="Frontend" v="React/Vite prototypes · production dashboard untouched" />
      <KV k="Agent orchestration" v="existing agents + A–K · ticket engine (live) + recorded trace" />
      <KV k="Risk services" v="MANDATE_LIMITS · ExecutionGate can_execute() → False" />
      <KV k="Broker connector" v="MT5 (not connected) · paper [SYNTHETIC] · mutations DENY-ALL" />
      <KV k="Event store" v="audit.db + research artifacts (recorded playback)" />
      <KV k="Daily report" v="07:00 EAT · Africa/Dar_es_Salaam" />
      {denyBtn("ACKNOWLEDGE")}
    </>
  );
}
