import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import type { ShellPageProps } from "@/app/featureModule";
import { fetchBridgeSnapshot, type BridgeSnapshot, type BridgeTerminal } from "../api";
import "./broker-fleet.css";

type Tab = "overview" | "terminals" | "agents" | "guardrails";
type SessionKey = "Asia" | "London" | "New York" | "Overlap";
const APPROVED_FX_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "GBPJPY", "EURJPY"] as const;
type Profile = {
  id: number;
  name: string;
  path: string;
  server: string;
  account: string;
  symbols: string[];
  discoverAllFx: boolean;
  state: "DRAFT" | "CONNECTED";
};
const SESSION_KEYS: SessionKey[] = ["Asia", "London", "New York", "Overlap"];
const FIXED_RISK = [
  { value: "0.25%", label: "Risk / trade" },
  { value: "1%", label: "Daily loss" },
  { value: "5%", label: "Overall drawdown" },
  { value: "0.75%", label: "Aggregate open risk" },
  { value: "2×", label: "Gross leverage cap" },
  { value: "3", label: "Concurrent positions" },
  { value: "6", label: "Accepted entries / EAT day" },
  { value: "2", label: "Entries / symbol / EAT day" },
];

const OFFLINE_BRIDGE: BridgeSnapshot = {
  reachable: false, platform_supported: false, terminal_count: 0, worker_count: 0, terminals: [],
};

export default function BrokerFleetPage(_props: ShellPageProps) {
  const [tab, setTab] = useState<Tab>("overview");
  const [profileName, setProfileName] = useState("Demo Broker 1");
  const [terminalPath, setTerminalPath] = useState("C:\\Program Files\\Broker MT5 Demo\\terminal64.exe");
  const [serverName, setServerName] = useState("");
  const symbolInput = APPROVED_FX_PAIRS.join(", ");
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [bridge, setBridge] = useState<BridgeSnapshot>(OFFLINE_BRIDGE);
  const [savedMessage, setSavedMessage] = useState("");
  const [sessionCaps, setSessionCaps] = useState<Record<SessionKey, string>>({
    Asia: "", London: "", "New York": "", Overlap: "",
  });
  const [sessionWindows, setSessionWindows] = useState<Record<SessionKey, { start: string; end: string }>>({
    Asia: { start: "", end: "" },
    London: { start: "", end: "" },
    "New York": { start: "", end: "" },
    Overlap: { start: "", end: "" },
  });
  const [newsBefore, setNewsBefore] = useState("");
  const [newsAfter, setNewsAfter] = useState("");
  const [rolloverBefore, setRolloverBefore] = useState("");
  const [rolloverAfter, setRolloverAfter] = useState("");
  const [eatNow, setEatNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setEatNow(new Date()), 15_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), 1500);
      try {
        const snapshot = await fetchBridgeSnapshot(controller.signal);
        if (active) setBridge(snapshot);
      } catch {
        if (active) setBridge(OFFLINE_BRIDGE);
      } finally {
        window.clearTimeout(timeout);
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 3_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const refreshBridge = async () => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 1500);
    try { setBridge(await fetchBridgeSnapshot(controller.signal)); }
    catch { setBridge(OFFLINE_BRIDGE); }
    finally { window.clearTimeout(timeout); }
  };

  const eatClock = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Dar_es_Salaam",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(eatNow);

  function parseSymbols(raw: string) {
    const submitted = [...new Set(raw.split(/[\s,;]+/).map((s) => s.trim().toUpperCase()).filter(Boolean))];
    return submitted.filter((symbol) => (APPROVED_FX_PAIRS as readonly string[]).includes(symbol));
  }

  function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = parseSymbols(symbolInput);
    const next: Profile = {
      id: Date.now(),
      name: profileName.trim() || `Demo broker ${profiles.length + 1}`,
      path: terminalPath.trim(),
      server: serverName.trim(),
      account: "", 
      symbols: clean,
      discoverAllFx: false,
      state: "DRAFT",
    };
    setProfiles((current) => [...current, next]);
    setSavedMessage(`${next.name} added as a disconnected draft. Nothing was sent to MT5.`);
    window.setTimeout(() => setSavedMessage(""), 5000);
  }

  function exportDraft() {
    const payload = {
      schema_version: 1,
      mode: "READ_ONLY",
      broker_id: profileName.trim() || "broker-demo",
      terminal: {
        executable_path: terminalPath.trim(),
        discovered_account_fingerprint: null,
        account_approval: "PENDING_LOCAL_APPROVAL",
        server_name: serverName.trim() || null,
      },
      symbols: {
        canonical_priority_list: APPROVED_FX_PAIRS,
        discover_all_tradeable_fx_pairs: false,
        xauusd_enabled: false,
        discovered_by_terminal: false,
        note: "Only the nine approved Forex instruments are eligible. The active terminal must resolve exact broker aliases; XAUUSD stays disabled.",
      },
      clock: { timezone: "Africa/Dar_es_Salaam", canonical_storage_timezone: "UTC" },
      runtime: { health_check_seconds: 120, demo_only: true },
      risk_guardrails: {
        risk_per_trade_percent: 0.25,
        daily_loss_limit_percent: 1,
        max_overall_drawdown_percent: 5,
        max_aggregate_open_risk_percent: 0.75,
        max_effective_portfolio_leverage: 2,
        max_concurrent_positions: 3,
        max_entries_per_eat_day: 6,
        max_entries_per_symbol_per_eat_day: 2,
        risk_timezone: "Africa/Dar_es_Salaam",
      },
      sessions: Object.fromEntries(SESSION_KEYS.map((key) => [key, { start_eat: sessionWindows[key].start || null, end_eat: sessionWindows[key].end || null, max_spread_points: sessionCaps[key] ? Number(sessionCaps[key]) : null, enabled: false }])),

      rollover_block_minutes_before: rolloverBefore ? Number(rolloverBefore) : null,
      rollover_block_minutes_after: rolloverAfter ? Number(rolloverAfter) : null,
      high_impact_news_block_minutes_before: newsBefore ? Number(newsBefore) : null,
      high_impact_news_block_minutes_after: newsAfter ? Number(newsAfter) : null,
      safety: { require_server_side_sl_tp: true, reject_if_unprofitable_at_double_cost: true, entries_enabled: false },
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${(profileName || "broker-demo").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.demo-profile.json`;
    anchor.click();
    URL.revokeObjectURL(url);
    setSavedMessage("Read-only profile exported. No credentials are included and the profile is not execution-capable.");
    window.setTimeout(() => setSavedMessage(""), 5000);
  }

  return (
    <div className="fleet-page">
      <header className="fleet-topline">
        <div>
          <div className="fleet-eyebrow"><span className="fleet-eyebrow-dot" /> LOCAL MT5 OPERATIONS</div>
          <h1>Broker Fleet <span className="fleet-title-mark">/</span> Control</h1>
          <p className="fleet-subtitle">One isolated terminal per broker. Discover eligible symbols, compare net evidence, and keep every decision auditable.</p>
        </div>
        <div className="fleet-top-actions">
          <div className="fleet-clock"><span className="fleet-live-dot" /> EAT <b>{eatClock}</b></div>
          <div className="fleet-mode"><span className="fleet-mode-dot" /> SHADOW · READ ONLY</div>
        </div>
      </header>

      <div className="fleet-safety-banner" role="status">
        <span className="fleet-banner-icon">⛨</span>
        <div><strong>Broker mutations are disabled.</strong><span> {bridge.reachable ? `${bridge.terminal_count} terminal(s) discovered in read-only mode; account identity remains pending local approval.` : "No MT5 bridge is connected. Research data is unavailable until the local read-only bridge connects."} No orders are being simulated.</span></div>
        <span className="fleet-banner-chip">LOCAL DRAFT</span>
      </div>

      <nav className="fleet-tabs" aria-label="Broker fleet sections">
        {(["overview", "terminals", "agents", "guardrails"] as Tab[]).map((item) => (
          <button key={item} className={tab === item ? "fleet-tab active" : "fleet-tab"} onClick={() => setTab(item)}>
            <span className="fleet-tab-icon">{{ overview: "◫", terminals: "▤", agents: "✳", guardrails: "⛨" }[item]}</span>
            {item === "guardrails" ? "Safety & inputs" : item.charAt(0).toUpperCase() + item.slice(1)}
          </button>
        ))}
        <span className="fleet-tab-meta">CONFIG DRAFT · NOT CONNECTED</span>
      </nav>

      {tab === "overview" && (
        <main className="fleet-content">
          <section className="fleet-metrics" aria-label="Fleet status">
            <MetricCard label="READ-ONLY TERMINALS" value={`${bridge.terminals.filter((t) => t.state === "CONNECTED_UNAPPROVED").length}`} detail={bridge.reachable ? `${bridge.worker_count} monitor worker(s)` : "local bridge offline"} icon="▤" tone="blue" />
            <MetricCard label="BROKER SYMBOLS" value={bridge.reachable ? `${bridge.terminals.reduce((n, t) => n + Number(t.fx_pair_count ?? 0), 0)}` : "—"} detail={bridge.reachable ? "reported by terminal(s)" : "awaiting terminal scan"} icon="⌕" tone="violet" />
            <MetricCard label="AGENTS" value="0 / 4" detail="workers not connected" icon="✳" tone="amber" />
            <MetricCard label="MODE" value="READ ONLY" detail="mutations disabled" icon="⛨" tone="green" />
          </section>

          <div className="fleet-grid fleet-grid-overview">
            <section className="fleet-panel fleet-setup-panel">
              <PanelHeader index="01" title="Add a broker terminal" subtitle="Each profile maps to one local MT5 terminal and one isolated process." />
              <form className="fleet-form" onSubmit={saveProfile}>
                <div className="fleet-form-row two">
                  <Field label="BROKER PROFILE NAME"><input value={profileName} onChange={(e) => setProfileName(e.target.value)} placeholder="e.g. Broker Demo A" /></Field>
                  <Field label="MT5 SERVER (READ FROM TERMINAL)"><input value={serverName} onChange={(e) => setServerName(e.target.value)} placeholder="Exact server name from MT5" /></Field>
                </div>
                <Field label="TERMINAL EXECUTABLE PATH"><input value={terminalPath} onChange={(e) => setTerminalPath(e.target.value)} placeholder="C:\\Broker MT5\\terminal64.exe" spellCheck={false} /></Field>
                <div className="fleet-form-row two">
                  <Field label="ACCOUNT IDENTITY"><div className="fleet-secret-field"><span>Read from active MT5 terminal</span><code>MASKED FINGERPRINT · APPROVAL PENDING</code></div></Field>
                  <Field label="CREDENTIALS"><div className="fleet-secret-field"><span>Never requested or stored</span><code>MT5 SESSION ONLY</code></div></Field>
                </div>
                <Field label="APPROVED SYMBOL UNIVERSE (LOCKED)"><input value={symbolInput} readOnly aria-readonly="true" /></Field>
                <div className="fleet-symbol-chips">{parseSymbols(symbolInput).map((symbol) => <span className="fleet-symbol" key={symbol}>{symbol}<i>pending mapping</i></span>)}</div>
                <div className="fleet-discovery-toggle"><span><b>Approved universe: nine Forex pairs</b><small>Only approved pairs are retained. Broker aliases are read and ambiguity is reported; XAUUSD is disabled.</small></span><em>FIXED</em></div>
                <div className="fleet-form-actions">
                  <button className="fleet-btn fleet-btn-primary" type="submit"><span>＋</span> Add draft profile</button>
                  <button className="fleet-btn fleet-btn-quiet" type="button" onClick={exportDraft}>Export read-only profile <span>↗</span></button>
                </div>
                {savedMessage && <div className="fleet-inline-success" role="status">✓ {savedMessage}</div>}
              </form>
            </section>

            <aside className="fleet-side-stack">
              <section className="fleet-panel fleet-bridge-panel">
                <PanelHeader index="LINK" title="Windows MT5 bridge" subtitle="Local PC · same-machine terminal access" />
                <div className="fleet-bridge-state"><span className={`fleet-state-orb ${bridge.reachable ? "online" : "offline"}`} /><div><strong>{bridge.reachable ? (bridge.terminal_count ? `${bridge.terminal_count} terminal(s) discovered` : "Bridge online · waiting for MT5") : "Bridge not detected"}</strong><small>{bridge.reachable ? `${bridge.worker_count} worker(s) · refreshed just now` : "Local bridge heartbeat unavailable"}</small></div></div>
                <div className="fleet-bridge-route"><span>Browser UI</span><b className="route-ok">{bridge.reachable ? "✓" : "×"}</b><span>Local bridge</span><b className={bridge.terminal_count ? "route-ok" : ""}>{bridge.terminal_count ? "✓" : "×"}</b><span>MT5 terminal</span></div>
                <button className={bridge.reachable ? "fleet-btn fleet-btn-quiet" : "fleet-btn fleet-btn-disabled"} type="button" disabled={!bridge.reachable} onClick={() => void refreshBridge()} title={bridge.reachable ? "Refresh read-only terminal status" : "Install the Windows-local monitor first"}>Refresh terminal scan <span>↻</span></button>
                <p className="fleet-help">The browser never connects directly to MT5. A Windows-local service is required for terminal discovery and broker-safe execution.</p>
              </section>
              <section className="fleet-panel fleet-safety-mini">
                <PanelHeader index="SAFE" title="Hard limits" subtitle="Read-only in this setup screen" />
                <div className="fleet-limit-list">{FIXED_RISK.map((r) => <div key={r.label}><span>{r.label}</span><b>{r.value}</b></div>)}</div>
                <div className="fleet-safety-foot"><span className="fleet-check">✓</span> Server-side SL + TP required <span className="fleet-check">✓</span> Reject at 2× costs</div>
              </section>
            </aside>
          </div>

          <section className="fleet-panel fleet-agent-overview">
            <div className="fleet-agent-title"><PanelHeader index="02" title="Agent workbench" subtitle="Planned workflow · no agents are running in this preview." /><button className="fleet-btn fleet-btn-disabled" disabled title="Install and connect the Windows worker before queuing agents">Queue research run <span>↗</span></button></div>
            <div className="fleet-agent-grid">
              <AgentCard icon="⌕" name="Discovery" role="Broker symbols & trading specs" status="WAITING FOR BRIDGE" tone="blue" />
              <AgentCard icon="◉" name="Market data" role="Per-broker M1 / M5 history" status="WAITING FOR BRIDGE" tone="violet" />
              <AgentCard icon="▥" name="Cost analyst" role="Spread · commission · slippage" status="BLOCKED · NO COSTS" tone="amber" />
              <AgentCard icon="⛨" name="Risk guardian" role="News · limits · reconciliation" status="POLICY DEFINED · INACTIVE" tone="green" />
            </div>
          </section>
        </main>
      )}

      {tab === "terminals" && (
        <main className="fleet-content">
          <div className="fleet-section-heading"><div><div className="fleet-eyebrow">TERMINAL ISOLATION</div><h2>Broker profiles</h2><p>One configuration and process per terminal. No shared symbol state or credentials.</p></div><button className="fleet-btn fleet-btn-primary" onClick={() => setTab("overview")}>＋ New profile</button></div>
          {bridge.terminals.length === 0 && profiles.length === 0 ? <EmptyState title={bridge.reachable ? "Bridge is waiting for MT5" : "No broker terminals detected"} detail="Open an MT5 terminal on this Windows PC after installing the local monitor. Broker identities and suffixes are read from that terminal, not guessed." /> : <div className="fleet-profile-list">{bridge.terminals.map((terminal) => <TerminalRow key={terminal.terminal_id} terminal={terminal} />)}{profiles.map((profile) => <div className="fleet-profile-row" key={profile.id}><div className="fleet-profile-icon">▤</div><div className="fleet-profile-main"><strong>{profile.name}</strong><span>{profile.path}</span><small>{profile.server || "Server not reported"} · Account {profile.account || "not set"}</small></div><span className="fleet-pill pending">DRAFT / OFFLINE</span><div className="fleet-profile-symbols">{profile.discoverAllFx && <em className="auto">ALL FX AUTO</em>}{profile.symbols.map((s) => <em key={s}>{s}</em>)}</div></div>)}</div>}
          <div className="fleet-note"><b>Discovery policy</b><span>Read the connected terminal's available symbols and contract specs; validate each candidate independently. A suffix is broker-specific and is never copied across profiles.</span></div>
        </main>
      )}

      {tab === "agents" && (
        <main className="fleet-content">
          <div className="fleet-section-heading"><div><div className="fleet-eyebrow">OBSERVABILITY</div><h2>Agent activity</h2><p>Evidence view for research workers, data jobs, connection events, and guard decisions.</p></div><span className="fleet-pill offline">NO WORKER CONNECTED</span></div>
          <div className="fleet-grid fleet-grid-agents">
            <section className="fleet-panel"><PanelHeader index="QUEUE" title="Planned workflow" subtitle="Tasks appear here only after the local orchestrator reports them." />{[
              ["01", "Discover broker symbols", "Read-only terminal inventory", "Waiting for bridge"],
              ["02", "Pull broker-specific bars", "M1/M5 · preserve broker namespace", "Waiting for bridge"],
              ["03", "Measure costs & stress", "Reject if not profitable at 2× costs", "Needs verified cost inputs"],
              ["04", "Validate candidates", "Out-of-sample / session-level report", "Blocked by data"],
            ].map((row) => <div className="fleet-work-row" key={row[0]}><b>{row[0]}</b><div><strong>{row[1]}</strong><small>{row[2]}</small></div><span>{row[3]}</span></div>)}</section>
            <section className="fleet-panel"><PanelHeader index="EVENTS" title="Agent event stream" subtitle="Truthful status · no synthetic activity" /><div className="fleet-empty-tape"><span className="fleet-empty-glyph">✳</span><strong>No agent events recorded</strong><small>Connect the Windows-local runner to see discovery, data, validation and risk decisions.</small></div></section>
          </div>
        </main>
      )}

      {tab === "guardrails" && (
        <main className="fleet-content">
          <div className="fleet-section-heading"><div><div className="fleet-eyebrow">CONFIGURATION GATES</div><h2>Safety & inputs</h2><p>Unknown thresholds keep entries blocked. This panel creates a draft; it cannot send orders.</p></div><span className="fleet-pill pending">FAIL-CLOSED</span></div>
          <div className="fleet-grid fleet-grid-safety">
            <section className="fleet-panel"><PanelHeader index="SESSION" title="Session spread limits" subtitle="Per-session points · must be sourced from each broker's own feed." />
              <div className="fleet-session-list">{SESSION_KEYS.map((session) => <div className="fleet-session-card" key={session}><div className="fleet-session-name">{session.toUpperCase()} <span>ENTRY WINDOW · EAT</span></div><div className="fleet-input-grid fleet-session-fields"><label className="fleet-field"><span>START</span><input type="time" value={sessionWindows[session].start} onChange={(e) => setSessionWindows((current) => ({ ...current, [session]: { ...current[session], start: e.target.value } }))} /></label><label className="fleet-field"><span>END</span><input type="time" value={sessionWindows[session].end} onChange={(e) => setSessionWindows((current) => ({ ...current, [session]: { ...current[session], end: e.target.value } }))} /></label><label className="fleet-field"><span>MAX SPREAD</span><div className="fleet-input-unit"><input inputMode="decimal" value={sessionCaps[session]} onChange={(e) => setSessionCaps((current) => ({ ...current, [session]: e.target.value }))} placeholder="Unset = block" /><em>points</em></div></label></div></div>)}</div>
              <div className="fleet-divider" />
              <PanelHeader index="ROLLOVER" title="Daily rollover block" subtitle="Minutes on each side of the broker's measured rollover." />
              <div className="fleet-input-grid two"><NumberField label="BLOCK BEFORE" value={rolloverBefore} onChange={setRolloverBefore} placeholder="Unset = block all entries" unit="min" /><NumberField label="BLOCK AFTER" value={rolloverAfter} onChange={setRolloverAfter} placeholder="Unset = block all entries" unit="min" /></div>
            </section>
            <section className="fleet-panel"><PanelHeader index="NEWS" title="High-impact news guard" subtitle="EAT display · UTC storage · verified calendar required." />
              <div className="fleet-news-tags">{["US CPI", "NFP", "FOMC", "ECB"].map((tag) => <span key={tag}>{tag}</span>)}</div>
              <div className="fleet-input-grid two"><NumberField label="BLOCK BEFORE" value={newsBefore} onChange={setNewsBefore} placeholder="Unset = block all entries" unit="min" /><NumberField label="BLOCK AFTER" value={newsAfter} onChange={setNewsAfter} placeholder="Unset = block all entries" unit="min" /></div>
              <div className="fleet-alert-box"><b>Fail closed</b><span>Missing, stale, or unparseable calendar data blocks entries. News windows need an approved free calendar source before use.</span></div>
              <div className="fleet-lock-box"><span>APPROVED MANDATE LIMITS</span><strong>0.25% trade risk · 1% daily loss · 5% drawdown · 0.75% aggregate risk · 2× leverage · 3 positions · 6 / 2 entries</strong><small>Displayed from the approved Dar Quant Desk mandate; live execution remains disabled.</small></div>
            </section>
          </div>
          <div className="fleet-footer-note">Schedules are authored in Africa/Dar_es_Salaam (UTC+3, no DST). Broker server time is normalized to UTC and rendered as EAT.</div>
        </main>
      )}
    </div>
  );
}

function MetricCard({ label, value, detail, icon, tone }: { label: string; value: string; detail: string; icon: string; tone: string }) {
  return <div className={`fleet-metric ${tone}`}><div className="fleet-metric-top"><span>{label}</span><i>{icon}</i></div><strong>{value}</strong><small>{detail}</small><div className="fleet-meter"><span /></div></div>;
}
function PanelHeader({ index, title, subtitle }: { index: string; title: string; subtitle: string }) {
  return <div className="fleet-panel-head"><span>{index}</span><div><h3>{title}</h3><p>{subtitle}</p></div></div>;
}
function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="fleet-field"><span>{label}</span>{children}</label>;
}
function NumberField({ label, value, onChange, placeholder, unit }: { label: string; value: string; onChange: (value: string) => void; placeholder: string; unit: string }) {
  return <label className="fleet-field"><span>{label}</span><div className="fleet-input-unit"><input type="number" min="0" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} /><em>{unit}</em></div></label>;
}
function AgentCard({ icon, name, role, status, tone }: { icon: string; name: string; role: string; status: string; tone: string }) {
  return <div className={`fleet-agent-card ${tone}`}><div className="fleet-agent-icon">{icon}</div><div className="fleet-agent-text"><strong>{name}</strong><span>{role}</span><small>{status}</small></div><span className="fleet-agent-led" /></div>;
}
function TerminalRow({ terminal }: { terminal: BridgeTerminal }) {
  const connected = terminal.state === "CONNECTED_UNAPPROVED";
  const stateClass = connected ? "pending" : "offline";
  const fingerprint = terminal.account?.account_fingerprint;
  const resolvedCount = Object.values(terminal.symbols ?? {}).filter((s) => s.status?.startsWith("RESOLVED")).length;
  return (
    <div className="fleet-profile-row">
      <div className="fleet-profile-icon">▤</div>
      <div className="fleet-profile-main">
        <strong>{terminal.account?.broker || "MetaTrader 5 terminal"}</strong>
        <span>{terminal.executable_path || terminal.terminal_id}</span>
        <small>{terminal.account?.server || "Server not reported"} · Account {terminal.account?.masked_login || "not reported"} · Fingerprint {fingerprint ? `${fingerprint.slice(0, 12)}…` : "pending"} · {resolvedCount || "—"} approved Forex mappings · {terminal.account?.account_approval || "approval unknown"}</small>
      </div>
      <span className={`fleet-pill ${stateClass}`}>{terminal.state.replaceAll("_", " ")}</span>
      <div className="fleet-profile-symbols"><em>{terminal.worker_running ? "MONITOR ACTIVE" : "WORKER WAITING"}</em><em>READ ONLY</em></div>
    </div>
  );
}
function EmptyState({ title, detail }: { title: string; detail: string }) {
  return <div className="fleet-empty-state"><span>⌘</span><strong>{title}</strong><p>{detail}</p></div>;
}
