import React, { useEffect, useMemo, useState } from "react";
import { useMarket } from "./market";
import { useAgents } from "./agents";
import { Ticker, DataBadge } from "./ui";
import PrototypeA from "./prototypes/PrototypeA";
import PrototypeB from "./prototypes/PrototypeB";
import PrototypeC from "./prototypes/PrototypeC";
import PrototypeD from "./prototypes/PrototypeD";
import PrototypeE from "./prototypes/PrototypeE";
import PrototypeS from "./prototypes/PrototypeS";
import ModeBar from "./ModeBar";

type Proto = "A" | "B" | "C" | "D" | "E" | "S";

const PROTOS: { id: Proto; name: string }[] = [
  { id: "S", name: "Trade Desk" },
  { id: "E", name: "Command Deck" },
  { id: "D", name: "Hybrid Desk" },
  { id: "C", name: "Quant Research" },
  { id: "B", name: "Scalping Terminal" },
  { id: "A", name: "Agent Control" },
];

export default function App() {
  const [proto, setProto] = useState<Proto>("S");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [density, setDensity] = useState<"comfortable" | "compact">("comfortable");
  const [motion, setMotion] = useState(true);

  const ready = useMarket((s) => s.ready);
  const liveStatus = useMarket((s) => s.liveStatus);
  const provenance = useMarket((s) => s.provenance);
  const retrievedUTC = useMarket((s) => s.retrievedUTC);
  const instruments = useMarket((s) => s.instruments);
  const session = useMarket((s) => s.session);
  const setMotionStore = useMarket((s) => s.setMotion);

  const agents = useAgents((s) => s.agents);
  const playing = useAgents((s) => s.playing);
  const setPlaying = useAgents((s) => s.setPlaying);
  const cursor = useAgents((s) => s.cursor);
  const events = useAgents((s) => s.events);
  const scrubTo = useAgents((s) => s.scrubTo);

  // Respect OS reduced-motion automatically.
  const [osReduced, setOsReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setOsReduced(mq.matches);
    const fn = () => setOsReduced(mq.matches);
    mq.addEventListener("change", fn);
    return () => mq.removeEventListener("change", fn);
  }, []);

  useEffect(() => { setMotionStore(motion && !osReduced); }, [motion, osReduced, setMotionStore]);

  const motionActive = motion && !osReduced;

  const liveLabel = useMemo(() => {
    if (liveStatus === "LIVE_FETCH_OK")
      return { cls: "pill live", text: "LIVE EXTERNAL FEED · READ-ONLY" };
    if (liveStatus === "LIVE_FETCH_FAILED_WAITING_FOR_DATA")
      return { cls: "pill warn", text: "LIVE FEED UNREACHABLE · WAITING_FOR_DATA · USING REAL SNAPSHOT" };
    return { cls: "pill warn", text: "EXTERNAL MARKET SNAPSHOT (real, build-time) · NOT A TRADING FEED" };
  }, [liveStatus]);

  if (!ready) {
    return (
      <div className="app" data-theme={theme}>
        <div className="grid" style={{ placeItems: "center", minHeight: "60vh" }}>
          <div className="panel" style={{ textAlign: "center" }}>
            <h3>Loading real market data…</h3>
            <div className="dbadge ext">EXTERNAL_MARKET_DATA</div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div
      className={`app ${motionActive ? "" : "motion-off"}`}
      data-theme={theme}
      data-density={density}
    >
      <header className="topbar">
        <div className="brand">
          <div className="logo" />
          <div>
            NEXUS QUANT DESK
            <div style={{ fontSize: 9, color: "var(--muted)", fontWeight: 500, letterSpacing: 1.2 }}>
              RESEARCH · VALIDATION · EXECUTION OPERATIONS
            </div>
          </div>
        </div>

        <nav className="proto-switch" aria-label="View selector">
          {PROTOS.map((p) => (
            <button key={p.id} className={proto === p.id ? "active" : ""} onClick={() => setProto(p.id)}>
              {p.name}
            </button>
          ))}
        </nav>

        <div className="controls">
          <label className="ctl">
            Theme
            <select value={theme} onChange={(e) => setTheme(e.target.value as never)}>
              <option value="dark">Dark</option>
              <option value="light">Light</option>
            </select>
          </label>
          <label className="ctl">
            Density
            <select value={density} onChange={(e) => setDensity(e.target.value as never)}>
              <option value="comfortable">Comfortable</option>
              <option value="compact">Compact</option>
            </select>
          </label>
          <button className="ctl" onClick={() => setMotion(!motion)}>
            Motion: {motionActive ? "ON" : "OFF"}{osReduced ? " (OS reduced)" : ""}
          </button>
          <button className="ctl" onClick={() => setPlaying(!playing)}>
            Events: {playing ? "PLAYING" : "PAUSED"} · {cursor + 1}/{events.length}
          </button>
        </div>
      </header>

      <ModeBar />

      <div className="status-strip">
        <span className={liveLabel.cls}><span className="dot" />{liveLabel.text}</span>
        <span className="pill"><span className="dot" style={{ background: "var(--accent2)" }} />
          AGENT FEED = RECORDED EVENT PLAYBACK · ≠ LIVE
        </span>
        <span className="pill bad"><span className="dot" />
          BROKER MUTATIONS: require LIVE mode + full arming gates (see the execution mode bar above)
        </span>
        <span className="pill warn"><span className="dot" />
          XAUUSD EXECUTION: DISABLED (research-only)
        </span>
        <span className="pill"><span className="dot" style={{ background: "var(--accent)" }} />
          {session.nowEAT} EAT · SESSIONS: {session.active.join("+") || "OFF"} · LIQUIDITY {(session.liquidityScore * 100).toFixed(0)}%
        </span>
      </div>

      <div style={{ padding: "8px 18px 0" }}>
        <Ticker instruments={instruments} />
      </div>

      <div style={{ padding: "7px 18px 0", display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
        <DataBadge cls="EXTERNAL_MARKET_DATA" label={`SOURCE: ${(provenance ?? "").slice(0, 60)}`} />
        <DataBadge cls="RECORDED_EVENT" label={`EVENTS: agents/bug_index.json · error_ledger · agent_handoffs · ledger (${events.length} records)`} />
        <DataBadge cls="MISSING" label="MT5 LIVE FEED: NOT CONNECTED (owner constraint)" />
        <input
          className="slider" type="range" min={0} max={Math.max(0, events.length - 1)}
          value={Math.max(0, cursor)} style={{ maxWidth: 260 }}
          onChange={(e) => scrubTo(Number(e.target.value))}
          aria-label="Recorded-event playback scrubber"
        />
      </div>

      <main>
        {proto === "A" && <PrototypeA />}
        {proto === "B" && <PrototypeB />}
        {proto === "C" && <PrototypeC />}
        {proto === "D" && <PrototypeD />}
        {proto === "E" && <PrototypeE />}
        {proto === "S" && <PrototypeS />}
      </main>

      <footer>
        <span>Every figure carries a data-class label. No synthetic prices, fills, results, or agent activity are shown.</span>
        <span>Snapshot retrieved: {retrieved_utc_placeholder(retrievedUTC)}</span>
        <span>Risk mandate: 0.25%/trade · 1% daily · 5% max DD · 0.75% open · 2x · 3 pos · 6/2 entries</span>
      </footer>
    </div>
  );
}

function retrieved_utc_placeholder(s: string) {
  return s || "—";
}
