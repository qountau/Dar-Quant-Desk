/**
 * ModeBar — persistent execution-mode control (visible on every screen).
 *
 * Reads LIVE engine state from GET /api/engine/authorization and drives the
 * real endpoints: POST /api/engine/mode (PAPER/SHADOW/LIVE) and
 * POST /api/engine/authorization/arm-live | disarm.
 *
 * The live-arming confirmation phrase is NEVER hardcoded here: the operator
 * types it in the modal and the exact string is sent to the backend, which is
 * the only place that knows the phrase.
 */
import React, { useCallback, useEffect, useState } from "react";
import { nseToken } from "./lib/api";

type AuthStatus = {
  state?: string;
  execution_mode?: string;
  live_arming_enabled?: boolean;
  account_approved?: boolean;
  account_observed?: boolean;
  disarm_reason?: string;
  armed_on_start?: boolean;
};

function errText(payload: unknown): string {
  const d = (payload as { detail?: unknown })?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object") {
    const o = d as { error?: string; detail?: string };
    return [o.error, o.detail].filter(Boolean).join(" — ") || JSON.stringify(d);
  }
  return JSON.stringify(payload);
}

async function call(path: string, body?: unknown): Promise<{ ok: boolean; status: number; text: string }> {
  const token = nseToken();
  try {
    const res = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "X-NSE-Token": token ?? "", "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const raw = await res.text();
    let text = raw;
    try {
      const j = JSON.parse(raw);
      text = res.ok
        ? `mode=${j.execution_mode ?? j.state ?? "?"} armed=${j.state === "LIVE_ARMED" ? "yes" : "no"}`
        : errText(j);
    } catch { /* keep raw */ }
    return { ok: res.ok, status: res.status, text };
  } catch (e) {
    return { ok: false, status: 0, text: `engine unreachable: ${String(e)}` };
  }
}

export default function ModeBar() {
  const [st, setSt] = useState<AuthStatus | null>(null);
  const [engineUp, setEngineUp] = useState<boolean | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string>("");
  const [modal, setModal] = useState(false);
  const [phrase, setPhrase] = useState("");

  const refresh = useCallback(async () => {
    const r = await call("/api/engine/authorization");
    setEngineUp(r.ok);
    if (r.ok) {
      try { setSt(JSON.parse((await (await fetch("/api/engine/authorization", { headers: { "X-NSE-Token": nseToken() ?? "" } })).text()))); } catch { /* keep */ }
    } else {
      setMsg(r.text);
    }
  }, []);

  useEffect(() => { refresh(); const t = setInterval(refresh, 15000); return () => clearInterval(t); }, [refresh]);

  async function switchMode(mode: string) {
    setBusy(mode);
    const r = await call("/api/engine/mode", { mode });
    setMsg(r.ok ? `switched to ${mode}` : `${r.status}: ${r.text}`);
    setBusy(null);
    refresh();
  }

  async function armLive() {
    setBusy("ARM");
    const m = await call("/api/engine/mode", { mode: "LIVE" });
    if (!m.ok) { setMsg(`${m.status}: ${m.text}`); setBusy(null); return; }
    const r = await call("/api/engine/authorization/arm-live", { confirmation: phrase });
    setMsg(r.ok ? `LIVE ARMED (${r.text})` : `${r.status}: ${r.text}`);
    setPhrase("");
    setModal(false);
    setBusy(null);
    refresh();
  }

  async function disarm() {
    setBusy("DISARM");
    const r = await call("/api/engine/authorization/disarm", {});
    const m = await call("/api/engine/mode", { mode: "PAPER" });
    setMsg(r.ok ? `disarmed${m.ok ? " · mode PAPER" : ""}` : `${r.status}: ${r.text}`);
    setBusy(null);
    refresh();
  }

  const armed = st?.armed === true || st?.state === "LIVE_ARMED";
  const mode = st?.execution_mode ?? "?";

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap",
                  padding: "6px 18px", borderBottom: "1px solid var(--line, #1e293b)",
                  background: "rgba(15,23,42,0.9)", position: "sticky", top: 0, zIndex: 50 }}>
      <strong style={{ letterSpacing: 1, fontSize: 12, color: "var(--accent, #38bdf8)" }}>
        ◆ EXECUTION MODE
      </strong>
      <span className="pill" style={{ fontWeight: 700 }}>
        <span className="dot" style={{ background: armed ? "#f87171" : "#34d399" }} />
        {mode}{armed ? " · ARMED" : ""}
      </span>
      <span className="pill">live_arming_enabled: {String(st?.live_arming_enabled ?? "…")}</span>
      <span className="pill">account: {st?.account_approved ? "approved" : st?.account_observed ? "observed" : "none"}</span>
      <span className="pill">engine: {engineUp === null ? "…" : engineUp ? "RUNNING" : "UNREACHABLE"}</span>
      {st?.disarm_reason ? <span className="pill warn">disarm: {st.disarm_reason}</span> : null}

      {(["PAPER", "SHADOW"] as const).map((m) => (
        <button key={m} className="ctl" disabled={busy !== null} onClick={() => switchMode(m)}>
          {busy === m ? "…" : `→ ${m}`}
        </button>
      ))}
      <button className="ctl" disabled title="not supported by this engine build (no MT5_DEMO execution mode)">
        → MT5_DEMO (unsupported)
      </button>
      <button className="ctl" disabled={busy !== null}
              style={{ borderColor: "#f87171", color: "#f87171" }}
              onClick={() => setModal(true)}>
        {busy === "ARM" ? "…" : "→ LIVE"}
      </button>
      <button className="ctl" disabled={busy !== null} onClick={disarm}>
        {busy === "DISARM" ? "…" : "DISARM"}
      </button>
      {msg ? <span style={{ fontSize: 11, color: msg.startsWith("switched") || msg.startsWith("disarmed") || msg.startsWith("LIVE") ? "#34d399" : "#f87171" }}>{msg}</span> : null}

      {modal && (
        <div style={{ position: "fixed", inset: 0, background: "rgba(2,6,23,0.75)", zIndex: 100,
                      display: "flex", alignItems: "center", justifyContent: "center" }}
             onClick={() => setModal(false)}>
          <div onClick={(e) => e.stopPropagation()}
               style={{ background: "#0b1120", border: "1px solid #f87171", borderRadius: 10,
                        padding: 20, width: 420, maxWidth: "90vw" }}>
            <h3 style={{ margin: "0 0 8px", fontSize: 14 }}>Live execution arming</h3>
            <p style={{ fontSize: 12, color: "#94a3b8", lineHeight: 1.5 }}>
              Arming requires the runtime flag AND the engine env opt-in AND the exact
              typed confirmation phrase from your mandate. The phrase is never stored
              in this page — type it below; the backend verifies it.
            </p>
            <input autoFocus type="password" value={phrase} onChange={(e) => setPhrase(e.target.value)}
                   placeholder="type the exact arming phrase from your mandate"
                   style={{ width: "100%", padding: "8px 10px", borderRadius: 6,
                            border: "1px solid #334155", background: "#111827", color: "#e2e8f0" }} />
            <div style={{ display: "flex", gap: 8, marginTop: 12, justifyContent: "flex-end" }}>
              <button className="ctl" onClick={() => setModal(false)}>Cancel</button>
              <button className="ctl" disabled={!phrase.trim() || busy !== null}
                      style={{ borderColor: "#f87171", color: "#f87171" }}
                      onClick={armLive}>
                {busy === "ARM" ? "arming…" : "Confirm arming"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
