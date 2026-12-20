import { getLegacy } from "@/api/client";

export type BridgeTerminal = {
  terminal_id: string;
  executable_path?: string;
  state: string;
  mode: string;
  account?: {
    broker?: string;
    server?: string;
    account_type?: string;
    account_currency?: string;
    masked_login?: string;
    account_fingerprint?: string;
    account_approval?: string;
    balance?: number;
    equity?: number;
    free_margin?: number;
    used_margin?: number;
  };
  symbols?: Record<string, { status?: string; broker_symbol?: string; spec?: Record<string, unknown> | null }>;
  positions?: unknown[];
  pending_orders?: unknown[];
  trading_enabled?: boolean;
  fx_pair_count?: number;
  tradeable_symbol_count?: number;
  worker_running?: boolean;
};

export type BridgeSnapshot = {
  reachable: boolean;
  platform_supported: boolean;
  terminal_count: number;
  worker_count: number;
  terminals: BridgeTerminal[];
};

type BridgeHealth = {
  platform_supported?: boolean;
  terminal_count?: number;
  worker_count?: number;
};

type BridgeTerminalList = { terminals?: BridgeTerminal[] };

/** Read-only local MT5 bridge status, routed through the shared auth/timeout pipeline. */
export async function fetchBridgeSnapshot(signal?: AbortSignal): Promise<BridgeSnapshot> {
  const [health, terminalData] = await Promise.all([
    getLegacy<BridgeHealth>("/mt5-bridge/health", signal),
    getLegacy<BridgeTerminalList>("/mt5-bridge/api/bridge/terminals", signal),
  ]);
  return {
    reachable: true,
    platform_supported: health.platform_supported === true,
    terminal_count: Number(health.terminal_count ?? 0),
    worker_count: Number(health.worker_count ?? 0),
    terminals: Array.isArray(terminalData.terminals) ? terminalData.terminals : [],
  };
}
