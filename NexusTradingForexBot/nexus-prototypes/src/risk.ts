/** RISK MANDATE — real constants, UNCHANGED. Do not edit without owner mandate. */
export const RISK = {
  riskPerTradePct: 0.25,
  dailyLossLimitPct: 1.0,
  maxDrawdownPct: 5.0,
  aggregateOpenRiskPct: 0.75,
  maxLeverage: 2,
  maxSimultaneousPositions: 3,
  maxNewEntriesPerEATDay: 6,
  maxNewEntriesPerInstrumentPerEATDay: 2,
  approvedFXPairs: [
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD",
    "USDCHF", "NZDUSD", "EURJPY", "GBPJPY",
  ],
  xauusdExecutionEnabled: false,
  liveArmingEnabled: false,
  executionMode: "SHADOW / READ_ONLY",
  brokerMutations: "DENY-ALL",
  consolidatedReportTime: "07:00 EAT (Africa/Dar_es_Salaam)",
  monitoringTimeframes: ["M1", "M5", "M15", "H1 (context only)"],
} as const;

/** Real trading rules recorded in the project's audit store (trading_rules_config). */
export const RECORDED_RULES = [
  { rule: "RULE_FVG_SNIPER_FILL", category: "Price Hunting & SMC", enabled: false, params: "fvg_timeframe=M1, fvg_min_size_pip=0.5" },
  { rule: "RULE_JUDAS_SWING_FADE", category: "Price Hunting & SMC", enabled: false, params: "asian_range_pip=15.0, fade_reversal_ticks=5" },
];
