import React, { useState } from "react";
import { useMarket } from "../market";
import { Panel, Stat, CandleChart, SessionRing, DataBadge, KV, Meter } from "../ui";
import { RISK, RECORDED_RULES } from "../risk";

/** Institutional Scalping Terminal.
 *  Dense analysis view. Charts animate REAL bars; suitability metrics are
 *  computed from real volatility. Spread is a USER ASSUMPTION (broker not
 *  connected) — labelled as such, never presented as measured. */
export default function PrototypeB() {
  const instruments = useMarket((s) => s.instruments);
  const session = useMarket((s) => s.session);
  const [sel, setSel] = useState("XAUUSD");
  const [spreadPips, setSpreadPips] = useState(8);

  const inst = instruments[sel] ?? Object.values(instruments)[0];
  const pipSize = sel === "USDJPY" ? 0.01 : sel === "XAUUSD" ? 0.1 : 0.0001;
  const atrPips = inst ? inst.atr / pipSize : 0;
  const costRT = spreadPips * 2;
  const rrBreakeven = atrPips ? costRT / atrPips : 0;
  // scalping suitability score from REAL volatility vs ASSUMED cost
  const suitability = inst ? Math.max(0, Math.min(1, (atrPips - costRT) / (atrPips || 1))) : 0;
  const regimeLabel = inst?.regime ?? "MISSING";

  return (
    <div className="grid" style={{ gridTemplateColumns: "260px 1fr 320px" }}>
      {/* ---- instrument list (real prices) ---- */}
      <Panel title="INSTRUMENTS · REAL DATA" right={<DataBadge cls="EXTERNAL_MARKET_DATA" />}>
        {Object.values(instruments).map((i) => (
          <button
            key={i.name}
            onClick={() => setSel(i.name)}
            style={{
              all: "unset", display: "block", width: "100%", cursor: "pointer",
              padding: "8px 10px", borderRadius: 8, marginBottom: 6,
              border: `1px solid ${i.name === sel ? "var(--accent)" : "var(--border)"}`,
              background: i.name === sel ? "color-mix(in srgb, var(--accent) 12%, transparent)" : "var(--panel2)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <b style={{ fontFamily: "var(--mono)" }}>{i.name}</b>
              <span className={i.changePct >= 0 ? "up" : "down"} style={{ fontFamily: "var(--mono)" }}>
                {i.changePct >= 0 ? "▲" : "▼"}{Math.abs(i.changePct).toFixed(3)}%
              </span>
            </div>
            <div style={{ fontFamily: "var(--mono)", fontSize: 11, color: "var(--muted)", marginTop: 3 }}>
              {i.last.toFixed(i.name === "USDJPY" ? 2 : 5)} · ATR {i.atr.toFixed(i.name === "XAUUSD" ? 2 : 5)}
            </div>
            <div style={{ marginTop: 5 }}><Meter value={i.atrPercentile} /></div>
            <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
              <span className="dbadge ext">M5 REAL</span>
              <span className={`schip ${i.regime === "EXPANSION" ? "RUNNING" : "IDLE"}`}>{i.regime}</span>
            </div>
            {i.name === "XAUUSD" && (
              <div className="dbadge missing" style={{ marginTop: 5 }}>EXECUTION DISABLED · RESEARCH ONLY</div>
            )}
          </button>
        ))}
      </Panel>

      {/* ---- chart + scalping analysis ---- */}
      <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
        <Panel
          title={`${sel} · M5 SCALPING VIEW · ${regimeLabel}`}
          glow={inst?.atrPercentile}
          right={<>
            <DataBadge cls="EXTERNAL_MARKET_DATA" label="REAL BARS" />
            <DataBadge cls="DERIVED_FROM_MARKET_DATA" label="ATR/RSI/REGIME DERIVED" />
          </>}
        >
          {inst && <CandleChart bars={inst.bars} ema20={inst.ema20} ema50={inst.ema50} height={260} />}
          <div className="stat-row" style={{ marginTop: 10 }}>
            <Stat k="Last" v={inst?.last.toFixed(sel === "USDJPY" ? 2 : 5)} s="real price" cls={inst && inst.changePct >= 0 ? "up" : "down"} />
            <Stat k="ATR(14) M5" v={inst?.atr.toFixed(sel === "XAUUSD" ? 2 : 5)} s="derived from real bars" />
            <Stat k="ATR percentile" v={`${((inst?.atrPercentile ?? 0) * 100).toFixed(0)}%`} s="vs own recent history" />
            <Stat k="RSI(14)" v={inst?.rsi.toFixed(1)} s="derived" />
            <Stat k="EMA20 vs EMA50" v={inst && inst.ema20 > inst.ema50 ? "BULLISH" : "BEARISH"}
              s="derived trend state" cls={inst && inst.ema20 > inst.ema50 ? "up" : "down"} />
          </div>
        </Panel>

        <Panel title="SCALPING SUITABILITY · COST SENSITIVITY"
          right={<><DataBadge cls="ASSUMPTION" label={`SPREAD = USER ASSUMPTION`} /><DataBadge cls="MISSING" label="BROKER FEED NOT CONNECTED" /></>}>
          <div className="stat-row">
            <Stat k="Assumed spread" v={`${spreadPips} pips`} s="user-set — not measured" cls="flat" />
            <Stat k="Round-trip cost" v={`${costRT} pips`} s="2 × spread assumption" />
            <Stat k="Real ATR(14)" v={`${atrPips.toFixed(1)} pips`} s="from real M5 bars" />
            <Stat k="Cost / ATR" v={`${(rrBreakeven * 100).toFixed(1)}%`} s="breakeven hurdle per trade"
              cls={rrBreakeven > 0.5 ? "down" : "up"} />
            <Stat k="Suitability score" v={`${(suitability * 100).toFixed(0)}/100`}
              s="real vol vs assumed cost" cls={suitability > 0.6 ? "up" : suitability > 0.3 ? "flat" : "down"} />
          </div>
          <div style={{ marginTop: 10, display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 10, color: "var(--muted)", whiteSpace: "nowrap" }}>Spread sensitivity (pips)</span>
            <input className="slider" type="range" min={0} max={30} value={spreadPips}
              onChange={(e) => setSpreadPips(Number(e.target.value))} />
            <span style={{ fontFamily: "var(--mono)", minWidth: 24 }}>{spreadPips}</span>
          </div>
          <div style={{ fontSize: 9.5, color: "var(--muted)", marginTop: 8, lineHeight: 1.6 }}>
            Slippage/commission: MISSING (no broker connection) — the analysis deliberately
            refuses to invent them. When the live gateway is authorized, measured spreads
            replace this assumption and the label changes automatically.
          </div>
        </Panel>
      </div>

      {/* ---- right column: session, mandate, rules ---- */}
      <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
        <Panel title="SESSION CLOCK · AFRICA/DAR_ES_SALAAM">
          <SessionRing session={session} />
          <div className="stat-row" style={{ marginTop: 10 }}>
            <Stat k="Liquidity window" v={`${(session.liquidityScore * 100).toFixed(0)}%`} s="real session overlap" />
            <Stat k="Next consolidated report" v="07:00 EAT" s="daily intelligence" />
          </div>
        </Panel>

        <Panel title="RISK MANDATE · LOCKED">
          <KV k="Risk per trade" v={`${RISK.riskPerTradePct}%`} />
          <KV k="Daily loss limit" v={`${RISK.dailyLossLimitPct}%`} />
          <KV k="Max drawdown" v={`${RISK.maxDrawdownPct}%`} />
          <KV k="Leverage cap" v={`${RISK.maxLeverage}x`} />
          <KV k="Positions / day" v={`${RISK.maxSimultaneousPositions} open · ${RISK.maxNewEntriesPerEATDay} entries`} />
          <KV k="Per instrument / day" v={`${RISK.maxNewEntriesPerInstrumentPerEATDay} entries`} />
          <KV k="Execution gate" v="DENY-ALL · cannot execute" cls="down" />
          <KV k="XAUUSD execution" v="DISABLED" cls="down" />
          <div style={{ marginTop: 8, fontSize: 9.5, color: "var(--muted)" }}>
            Approved universe: {RISK.approvedFXPairs.join(", ")} (9 pairs).
            This terminal is read-only: no order path exists in this UI, and none can be
            enabled without backend authorization.
          </div>
        </Panel>

        <Panel title="STRATEGY RULES · RECORDED CONFIG" right={<DataBadge cls="RECORDED_EVENT" label="audit.store" />}>
          {RECORDED_RULES.map((r) => (
            <div key={r.rule} style={{ marginBottom: 9 }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <b style={{ fontFamily: "var(--mono)", fontSize: 10.5 }}>{r.rule}</b>
                <span className={`schip ${r.enabled ? "RUNNING" : "DISABLED"}`}>{r.enabled ? "ENABLED" : "DISABLED"}</span>
              </div>
              <div style={{ fontSize: 9, color: "var(--muted)", marginTop: 3 }}>{r.category} · {r.params}</div>
            </div>
          ))}
          <div style={{ fontSize: 9.5, color: "var(--muted)" }}>
            Real governance state from the project audit store — SMC rules are currently
            DISABLED. Enabling rules requires owner authorization; the UI only reflects state.
          </div>
        </Panel>
      </div>
    </div>
  );
}
