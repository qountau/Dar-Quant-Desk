/**
 * AGENT EVENT ENGINE — animations ONLY from genuine recorded events.
 *
 * Event source: real project artifacts (agents/bug_index.json, error_ledger,
 * agent_handoffs/, forensic reports, continuous execution ledger) extracted
 * to recorded_events.json with provenance. This is HISTORICAL PLAYBACK —
 * labelled "≠ LIVE" everywhere. A live binding slot exists for the real
 * backend /api endpoints and must show WAITING_FOR_DATA when absent.
 */
import { create } from "zustand";

import { loadEvents } from "./lib/api";
export type AgentState =
  | "IDLE" | "QUEUED" | "RUNNING" | "WAITING" | "BLOCKED"
  | "DEGRADED" | "FAILED" | "RETRYING" | "COMPLETED" | "DISABLED";

export interface RecEvent {
  ts: string;
  agent: string;
  kind: string;
  message: string;
  evidence: string;
  status: string;
}

export interface AgentVM {
  id: string;
  role: string;          // mandate responsibility letter
  title: string;
  state: AgentState;
  reason: string;
  eventsHandled: number;
  lastKind: string;
}

/** Mandate responsibilities A–K mapped onto the existing agent roster. */
export const AGENT_ROSTER: { id: string; role: string; title: string }[] = [
  { id: "data-intel", role: "A", title: "Data Intelligence" },
  { id: "research", role: "B", title: "Scalping Strategy Research" },
  { id: "backtest", role: "C", title: "Backtest & Walk-Forward" },
  { id: "trap", role: "D", title: "Trap / Failed-Trade Detection" },
  { id: "market-intel", role: "E", title: "Market Intelligence" },
  { id: "evaluator", role: "F", title: "Independent Evaluation" },
  { id: "risk", role: "G", title: "Risk & Safety Veto" },
  { id: "governance", role: "H", title: "Governance & Audit" },
  { id: "live-monitor", role: "I", title: "Live Monitoring (read-only)" },
  { id: "ops", role: "J", title: "Operations & Diagnostics" },
  { id: "supervisor", role: "K", title: "Supervisor" },
];

/** Which roster agent owns each recorded event kind. */
const KIND_AGENT: Record<string, string> = {
  FORENSIC_DEFECT_VERIFIED: "ops",
  FORENSIC_DEFECT_RECORDED: "ops",
  RUNTIME_ERROR_RECORDED: "ops",
  HANDOFF_RECORDED: "supervisor",
  PROMOTION_EVIDENCE_RECORDED: "governance",
  CANDIDATE_REGISTERED: "research",
  CANDIDATE_REJECTED: "research",
  BACKTEST_COMPLETED: "backtest",
  WALK_FORWARD_ARRIVED: "backtest",
  RISK_VETO: "risk",
  GATE_APPROVED: "governance",
  DEFECT_FIX_TESTED: "ops",
  DATA_INGEST: "data-intel",
};

/** 10-stage promotion pipeline (mandate) + which recorded events move it. */
export const PIPELINE_STAGES = [
  "PROPOSAL", "DATA_VALIDATION", "BACKTEST", "ROBUSTNESS", "WALK_FORWARD",
  "INDEPENDENT_REVIEW", "RISK_REVIEW", "GOVERNANCE", "HANDOVER", "OWNER_APPROVAL",
];

const KIND_STAGE: Record<string, number> = {
  CANDIDATE_REGISTERED: 0, DATA_INGEST: 1, BACKTEST_COMPLETED: 2,
  WALK_FORWARD_ARRIVED: 4, CANDIDATE_REJECTED: 3, RISK_VETO: 6,
  GATE_APPROVED: 7, HANDOFF_RECORDED: 8, PROMOTION_EVIDENCE_RECORDED: 7,
  DEFECT_FIX_TESTED: 2, FORENSIC_DEFECT_VERIFIED: 5, FORENSIC_DEFECT_RECORDED: 5,
  RUNTIME_ERROR_RECORDED: 5,
};

export function eventStage(ev: RecEvent): number {
  return KIND_STAGE[ev.kind] ?? -1;
}

const STATE_FOR_STATUS: Record<string, { s: AgentState; r: string }> = {
  COMPLETED: { s: "COMPLETED", r: "Recorded event completed — evidence attached" },
  BLOCKED: { s: "BLOCKED", r: "Blocked on external dependency / data (see evidence)" },
  RECORDED: { s: "IDLE", r: "Recorded for later remediation" },
};

interface AgentsStore {
  events: RecEvent[];
  cursor: number;          // playback position
  playing: boolean;
  agents: AgentVM[];
  pipelineProgress: number; // 0..10 based on playback
  maxStageSeen: number;
  load: () => Promise<void>;
  step: () => void;
  setPlaying: (p: boolean) => void;
  scrubTo: (i: number) => void;
}

function deriveAgents(events: RecEvent[], cursor: number): AgentVM[] {
  const seen = events.slice(0, cursor + 1);
  const counts: Record<string, number> = {};
  const lastByAgent: Record<string, RecEvent> = {};
  for (const ev of seen) {
    const a = KIND_AGENT[ev.kind] ?? "supervisor";
    counts[a] = (counts[a] ?? 0) + 1;
    lastByAgent[a] = ev;
  }
  const current = seen[seen.length - 1];
  const currentAgent = current ? KIND_AGENT[current.kind] ?? "supervisor" : "";
  return AGENT_ROSTER.map((a) => {
    const last = lastByAgent[a.id];
    let state: AgentState = "IDLE";
    let reason = "No recorded work in current playback window";
    if (last) {
      const m = STATE_FOR_STATUS[last.status] ?? { s: "IDLE" as AgentState, r: "Recorded" };
      state = m.s; reason = `${m.r} — last: ${last.kind}`;
    }
    if (a.id === currentAgent && cursor >= 0) {
      state = "RUNNING";
      reason = `Processing recorded event: ${current?.kind} — ${(current?.message ?? "").slice(0, 80)}`;
    }
    if (a.id === "live-monitor") {
      state = "WAITING";
      reason = "Live MT5 feed not connected — READ_ONLY / SHADOW mandate active";
    }
    if (a.id === "risk") {
      state = last?.status === "BLOCKED" ? "BLOCKED" : "IDLE";
      reason = "Veto authority armed — broker mutations DENY-ALL, live_arming_enabled=false";
    }
    return {
      id: a.id, role: a.role, title: a.title, state, reason,
      eventsHandled: counts[a.id] ?? 0,
      lastKind: last?.kind ?? "—",
    };
  });
}

export const useAgents = create<AgentsStore>((set, get) => ({
  events: [],
  cursor: -1,
  playing: true,
  agents: deriveAgents([], -1),
  pipelineProgress: 0,
  maxStageSeen: 0,

  load: async () => {
    const { events, __error } = await loadEvents();
    set({ events: events ?? [] });
  },

  step: () => {
    const st = get();
    if (!st.events.length) return;
    const cursor = Math.min(st.cursor + 1, st.events.length - 1);
    const ev = st.events[cursor];
    const stage = eventStage(ev);
    set({
      cursor,
      agents: deriveAgents(st.events, cursor),
      maxStageSeen: Math.max(st.maxStageSeen, stage),
      pipelineProgress: Math.max(st.maxStageSeen, stage) + (stage >= 0 ? 1 : 0),
    });
  },

  setPlaying: (p) => set({ playing: p }),

  scrubTo: (i) => {
    const st = get();
    const cursor = Math.max(0, Math.min(i, st.events.length - 1));
    let maxStage = 0;
    for (const ev of st.events.slice(0, cursor + 1)) {
      const s = eventStage(ev);
      if (s > maxStage) maxStage = s;
    }
    set({ cursor, agents: deriveAgents(st.events, cursor), maxStageSeen: maxStage, pipelineProgress: maxStage + (maxStage ? 1 : 0) });
  },
}));
