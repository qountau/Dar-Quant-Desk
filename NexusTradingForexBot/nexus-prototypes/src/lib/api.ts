/**
 * Authenticated API helper for the Dar Quant Desk trading-floor dashboard.
 *
 * RULES (mission §0):
 *  - every call goes to authenticated /api/... endpoints (X-NSE-Token / Bearer)
 *  - the token is provided at RUNTIME (localStorage `nse_token`, or
 *    window.__NSE_TOKEN__, or ?token=) — never hardcoded in committed code
 *  - when the API returns a structured error the UI shows that exact state
 *    (__error carries the code: MT5_NOT_CONNECTED / NO_DATA /
 *    AI_PROVIDER_NOT_CONFIGURED / NEWS_NOT_INGESTED / HTTP_<status>)
 *  - static public/data/*.json files are NEVER fetched
 */

export interface ApiEnvelope<T> {
  ok: boolean;
  source?: string | null;
  generated_at?: string;
  freshness_seconds?: number | null;
  data?: T;
  error?: string;
  detail?: string;
}

export function nseToken(): string | null {
  try {
    const w = window as unknown as { __NSE_TOKEN__?: string };
    const q = new URLSearchParams(window.location.search).get("token");
    return (
      localStorage.getItem("nse_token") || w.__NSE_TOKEN__ || q || null
    );
  } catch {
    return null;
  }
}

export async function apiGet<T>(path: string): Promise<ApiEnvelope<T>> {
  const headers: Record<string, string> = {};
  const tok = nseToken();
  if (tok) {
    headers["X-NSE-Token"] = tok;
    headers["Authorization"] = `Bearer ${tok}`;
  }
  try {
    const res = await fetch(path, { headers, cache: "no-store" });
    if (!res.ok) {
      let detail = "";
      try {
        const body = (await res.json()) as ApiEnvelope<T>;
        if (body && (body.error || body.detail)) {
          return body;
        }
      } catch {
        /* fall through */
      }
      return { ok: false, error: `HTTP_${res.status}`, detail };
    }
    return (await res.json()) as ApiEnvelope<T>;
  } catch (e) {
    return { ok: false, error: "NETWORK_ERROR", detail: String(e) };
  }
}

export async function apiPost<T>(path: string, body: unknown): Promise<ApiEnvelope<T>> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const tok = nseToken();
  if (tok) {
    headers["X-NSE-Token"] = tok;
    headers["Authorization"] = `Bearer ${tok}`;
  }
  try {
    const res = await fetch(path, {
      method: "POST", headers, cache: "no-store",
      body: JSON.stringify(body),
    });
    try {
      return (await res.json()) as ApiEnvelope<T>;
    } catch {
      return { ok: false, error: `HTTP_${res.status}` };
    }
  } catch (e) {
    return { ok: false, error: "NETWORK_ERROR", detail: String(e) };
  }
}

export async function apiGetText(path: string): Promise<ApiEnvelope<{ text: string }>> {
  const headers: Record<string, string> = {};
  const tok = nseToken();
  if (tok) {
    headers["X-NSE-Token"] = tok;
    headers["Authorization"] = `Bearer ${tok}`;
  }
  try {
    const res = await fetch(path, { headers, cache: "no-store" });
    const body = (await res.json()) as ApiEnvelope<{ markdown?: string; text?: string }>;
    if (!res.ok || !body.ok) {
      return { ok: false, error: body.error || `HTTP_${res.status}`, detail: body.detail };
    }
    return { ok: true, source: body.source, data: { text: body.data?.markdown ?? body.data?.text ?? "" } };
  } catch (e) {
    return { ok: false, error: "NETWORK_ERROR", detail: String(e) };
  }
}

/* ------------------------------------------------------------------ */
/* Adapters: server envelopes -> the shapes the desk panels already use */
/* ------------------------------------------------------------------ */

type AnyRec = Record<string, unknown>;

export interface RecEventRow {
  ts: string;
  agent: string;
  kind: string;
  message: string;
  evidence: string;
  status: string;
}

export async function loadEvents(): Promise<{ events: RecEventRow[]; __error?: string }> {
  const r = await apiGet<{ events: AnyRec[] }>("/api/agents/events");
  if (!r.ok || !r.data) return { events: [], __error: r.error };
  // map tf_events rows -> the RecEvent shape the desk timeline renders
  const events: RecEventRow[] = r.data.events.map((e) => ({
    ts: String(e.ts_utc ?? ""),
    agent: String(e.agent ?? ""),
    kind: String(e.action ?? ""),
    message: String(e.detail ?? ""),
    evidence: String(e.payload ?? ""),
    status: String(e.status ?? ""),
  }));
  return { events };
}

export async function loadCandles(
  symbolTf: string,
  count = 250,
): Promise<{ bars: number[][]; __error?: string }> {
  // symbolTf like "EURUSD_M5" -> live engine bars [t,o,h,l,c]
  const [symbol, tf] = symbolTf.split("_");
  const r = await apiGet<{ bars: AnyRec[] }>(
    `/api/agents/market/bars?symbol=${symbol}&timeframe=${tf || "M5"}&count=${count}`,
  );
  if (!r.ok || !r.data) return { bars: [], __error: r.error };
  const bars = r.data.bars.map((b) => [
    Number(b.t), Number(b.o), Number(b.h), Number(b.l), Number(b.c),
  ]);
  return { bars };
}

export async function loadCandlesMap(
  keys: string[],
  count = 250,
): Promise<{ map: Record<string, number[][]>; __error?: string }> {
  const map: Record<string, number[][]> = {};
  let err: string | undefined;
  for (const k of keys) {
    const r = await loadCandles(k, count);
    if (r.__error) err = r.__error;
    map[k] = r.bars;
  }
  return { map, __error: err };
}

export async function loadIntel(): Promise<{ intel: AnyRec; __error?: string }> {
  // instrument intel is derived from the live scanner rows (ATR/momentum/spread)
  const r = await apiGet<{ opportunities: AnyRec[] }>(
    "/api/agents/scanner/opportunities?limit=50",
  );
  if (!r.ok || !r.data) return { intel: {}, __error: r.error };
  const intel: AnyRec = {};
  for (const o of r.data.opportunities) {
    const sym = String(o.symbol);
    const metrics = typeof o.metrics === "string" ? JSON.parse(o.metrics) : (o.metrics || {});
    intel[sym] = {
      symbol: sym,
      atr_pips: o.atr_pips,
      atr: Number(metrics.atr_raw ?? 0),
      momentum: o.momentum,
      spread_pips: o.spread,
      session: o.session,
      source: o.source,
      ts_utc: o.ts_utc,
    };
  }
  return { intel };
}

export async function loadLearning(): Promise<AnyRec> {
  const r = await apiGet<AnyRec>("/api/agents/learning/summary");
  if (!r.ok || !r.data) {
    return {
      lessons: [],
      negatives_preserved: 0,
      adapted_priors: {},
      active_rules: [],
      fixed_verified: 0,
      __error: r.error,
      __detail: r.detail,
    };
  }
  return { ...(r.data as AnyRec), __error: undefined };
}

export async function loadFeed(): Promise<AnyRec> {
  const r = await apiGet<{ symbols: AnyRec; generated_utc: string; source_label?: string }>(
    "/api/agents/market/snapshot",
  );
  if (!r.ok || !r.data) {
    return { data_class: "SNAPSHOT", symbols: {}, __error: r.error, generated_utc: null };
  }
  return {
    data_class: "LIVE_TICK_FEED",
    generated_utc: r.data.generated_utc,
    source: r.data.source_label || r.source,
    symbols: r.data.symbols,
  };
}

export async function loadQueue(): Promise<AnyRec> {
  const r = await apiGet<AnyRec>("/api/agents/decisions/latest");
  return r.ok && r.data ? r.data : { queue_meta: {}, items: [], __error: r.error };
}

export async function loadCurves(): Promise<AnyRec> {
  const r = await apiGet<AnyRec>("/api/agents/portfolio/summary");
  if (!r.ok || !r.data) return { curves: [], __error: r.error, __detail: r.detail };
  const d = r.data as AnyRec;
  const eq = (d.equity_curve as AnyRec[]) || [];
  const points = eq.map((p, i) => ({ i, v: Number(p.equity) }));
  const vals = points.map((p) => p.v);
  return {
    curves:
      vals.length > 1
        ? [{
            symbol: "ACCOUNT", family: "EQUITY",
            label: `account equity (${r.source})`,
            points: vals, unit: "USD",
            n_trades: Number(d.closed_trades ?? 0),
            final_R: vals[vals.length - 1],
            oos_start_index: null,
            cost: { spread_pips: null },
            cost_class: "REALIZED",
          }]
        : [],
    __error: vals.length > 1 ? undefined : "NO_DATA",
  };
}

export async function loadReport(): Promise<{ text: string; __error?: string }> {
  const r = await apiGetText("/api/agents/report/daily");
  return r.ok && r.data ? { text: r.data.text } : { text: "", __error: r.error };
}
