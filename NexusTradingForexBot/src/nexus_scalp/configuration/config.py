"""
Configuration Management Engine
===============================
Provides environment-aware configuration parsing and validation.
Loads YAML configurations with fallback to environment overrides.

ROLE IN THE RUNTIME CONFIGURATION ARCHITECTURE (see `runtime_config.py`):

* ``AppConfig`` / section models here are the **bootstrap / import / export /
  compatibility schema** (a.k.a. "live.yaml role"). They are pure
  declarative dataclasses — *never* the authoritative runtime state.
* The authoritative runtime state is the versioned, immutable
  ``RuntimeConfiguration`` snapshot built by
  ``nexus_scalp.configuration.runtime_config`` (persistent store →
  validation → version → ConfigurationChanged → atomic runtime swap).
* Consumers MUST read the current runtime snapshot through
  ``RuntimeConfigStore.get_snapshot()`` (thread-safe, lock-free reads);
  they MUST NOT read / cache values captured at constructor time for the
  live-hot-path parameters documented in skill.md (effective scope
  LIVE_IMMEDIATE / NEXT_DECISION).
"""

import os
import re
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from nexus_scalp.candle_intelligence.config import CandleIntelligenceConfig
from nexus_scalp.configuration.storage_config import StorageConfig
from nexus_scalp.domain.enums import ExecutionMode
from nexus_scalp.model_lifecycle.learning_config import LearningConfig
from nexus_scalp.news.config import NewsConfig


class MultiSymbolConfig(BaseModel):
    """Multi-symbol scanning engine settings (mandate §4)."""

    enabled: bool = True
    per_symbol_contexts: bool = True
    scan_interval_ms: int = 1000
    scan_fast_ms: int = 250
    #: SECTION 03 (E10): per-pass scan BUDGET with fair round-robin rotation
    #: and never-scanned-first prioritisation. 0 = scan the FULL eligible set
    #: every pass (the default; matches mandate §4 "scan every eligible
    #: broker instrument"). >0 bounds each pass (backpressure for very large
    #: catalogues) — every instrument is still reached across passes.
    max_symbols_per_pass: int = 0
    #: SECTION 03 (E1): catalogue refresh cadence. The light refresh costs one
    #: catalogue read per interval and admits new / retires vanished broker
    #: symbols WITHOUT an application restart.
    catalog_refresh_sec: int = 60
    #: Full spec re-probe + universe re-govern cadence (catches trade-mode and
    #: contract changes on instruments already in the registry).
    catalog_full_probe_sec: int = 600
    #: Deterministic SMC signal engine for instruments with no compatible
    #: model (MODEL_NOT_AVAILABLE) — real proposals, never invented
    #: probabilities (mandate §5-6).
    deterministic_signals: bool = True
    #: Hard cap on the broker-discovered active universe (SECTION 1,
    #: master mandate D). This is a safety cap on catalogue enumeration,
    #: NOT a scope: it never silently drops instruments below a configured
    #: operator scope, and the default leaves the full catalogue free.
    max_instruments: int = 512


class LiveArmConfig(BaseModel):
    """LIVE authorization behavior (owner instruction 2026-12-21)."""

    auto_arm: bool = False


class ExecutionConfig(BaseModel):
    symbol: str = "XAUUSD"
    mode: ExecutionMode = ExecutionMode.PAPER
    timeframe: str = "M1"
    magic_number: int = 888101
    max_slippage_points: int = 30
    #: SECTION 1 (2026-12-22): the active universe is DYNAMICALLY DISCOVERED
    #: from the broker catalogue. This field is an EXPLICIT OPERATOR SCOPE:
    #: empty (= default) means NO restriction (every eligible discovered
    #: instrument is active); non-empty restricts LOUDLY (recorded per
    #: instrument with reason OPERATOR_RESTRICTED + source in the universe
    #: report and boot log — never silently). The historical XAUUSD-only
    #: default is gone: a static list must never silently override the
    #: broker catalogue (master mandate D).
    enabled_symbols: list[str] = Field(default_factory=list)
    # MULTI-SYMBOL (mandate 2026-12-21): per-symbol isolated contexts + fair
    # scan cadence; deterministic SMC signals for instruments without a model.
    multi_symbol: "MultiSymbolConfig" = Field(default_factory=MultiSymbolConfig)
    # LIVE auto-arm (owner instruction 2026-12-21): DEMO accounts arm without
    # ceremony; real-money keeps the typed confirmation unless owner orders.
    live: "LiveArmConfig" = Field(default_factory=LiveArmConfig)
    # Boot/security boundary for the local Dar Quant Desk profile. When enabled,
    # all live broker mutations pass through a process-local authorization gate;
    # authorization is never restored across restart. These are boot-only fields.
    require_local_authorization: bool = False
    authorization_mandate_digest: str = ""
    # Release latch remains false until all mandate risk limits and the real
    # broker integration are verified. It is deliberately boot-only.
    live_arming_enabled: bool = False

    @model_validator(mode="after")
    def _validate_local_authorization(self) -> "ExecutionConfig":
        digest = str(self.authorization_mandate_digest or "").strip().lower()
        if self.require_local_authorization and not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(
                "execution.authorization_mandate_digest must be a SHA-256 digest "
                "when require_local_authorization is enabled"
            )
        self.authorization_mandate_digest = digest
        return self


# SECTION 1 (2026-12-22): risk defaults = the OWNER'S approved mandate,
# resolved stricter-wins against configs/dar_quant_desk_mandate.yaml with
# per-field provenance (configuration/mandate.py). These are no longer
# placeholder values — see mandate.resolve_risk_mandate().
from nexus_scalp.configuration.mandate import (  # noqa: E402
    resolve_risk_mandate,
)

_MANDATE_EFFECTIVE, MANDATE_PROVENANCE, MANDATE_DIVERGENCES = resolve_risk_mandate()


class RiskConfig(BaseModel):
    max_account_drawdown_pct: float = Field(
        default=float(_MANDATE_EFFECTIVE["max_account_drawdown_pct"]), gt=0.0, le=100.0
    )
    risk_per_trade_pct: float = Field(
        default=float(_MANDATE_EFFECTIVE["risk_per_trade_pct"]), gt=0.0, le=100.0
    )
    max_concurrent_positions: int = Field(
        default=int(_MANDATE_EFFECTIVE["max_concurrent_positions"]), ge=1
    )
    max_spread_points: int = Field(default=60, ge=0)
    enforce_stop_loss: bool = True
    max_margin_usage_pct: float = Field(default=10.0, gt=0.0, le=100.0)
    max_allowed_lots: float = Field(default=2.0, gt=0.0)
    daily_loss_budget_pct: float = Field(
        default=float(_MANDATE_EFFECTIVE["daily_loss_budget_pct"]), gt=0.0, le=100.0
    )
    max_aggregate_open_risk_pct: float = Field(
        default=float(_MANDATE_EFFECTIVE["max_aggregate_open_risk_pct"]), gt=0.0, le=100.0
    )
    max_effective_portfolio_leverage: float = Field(
        default=float(_MANDATE_EFFECTIVE["max_effective_portfolio_leverage"]), gt=0.0
    )
    max_entries_per_eat_day: int = Field(
        default=int(_MANDATE_EFFECTIVE["max_entries_per_eat_day"]), ge=1
    )
    max_entries_per_symbol_per_eat_day: int = Field(
        default=int(_MANDATE_EFFECTIVE["max_entries_per_symbol_per_eat_day"]), ge=1
    )
    risk_day_timezone: str = str(_MANDATE_EFFECTIVE["risk_day_timezone"])
    strict_daily_baseline: bool = False
    # D-O3 (2026-12-24, Phase-2 mandate enforcement): the owner's mandate
    # YAML states minimum_lot_must_not_override_risk_limit: true — the
    # default now matches the mandate (fail closed). Micro accounts REJECT
    # instead of min-lot; a persisted True is refused by mandate_guard.
    allow_min_lot_risk_override: bool = False

    @model_validator(mode="after")
    def validate_risk_day_timezone(self) -> "RiskConfig":
        try:
            ZoneInfo(self.risk_day_timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("risk_day_timezone must name an installed IANA timezone") from exc
        return self


# [EXPANDED] SECTION 1 (2026-12-22): Grok (xAI) strategy-research configuration.
# The live research-agent integration is built in its own section; THIS is the
# configuration surface: deterministic resolution, honest BLOCKED states, and
# NO fabricated values when credentials are unavailable (master mandate F).
class GrokConfig(BaseModel):
    #: Official Grok API base (owner directive 2026-12-24, per current
    #: official docs: global host api.grok.com, OpenAI-compatible base
    #: https://api.grok.com/v1, Responses endpoint /responses, Bearer
    #: XAI_API_KEY). BOTH the base URL and the model stay configurable —
    #: api.x.ai is NOT the default when current docs specify api.grok.com.
    #: NOTE (S12-11): responses_path is appended to api_base_url verbatim,
    #: so with a /v1-suffixed base it must be "/responses" — the previous
    #: (".../v1", "/v1/responses") pair produced a doubled /v1/v1/ path.
    api_base_url: str = "https://api.grok.com/v1"
    responses_path: str = "/responses"
    model: str = ""
    #: Where the bearer key is read from. Approved secret management only —
    #: never source code, never logs. `env:XAI_API_KEY` or `secret_store`.
    api_key_source: str = "env:XAI_API_KEY"
    enabled: bool = False

    def resolve_credential(self) -> tuple[str, str]:
        """Return ``(state, detail)``. States: CONFIGURED, BLOCKED_MISSING_CREDENTIAL,
        BLOCKED_MISSING_MODEL. Never fabricates a credential or a response."""
        if not str(self.model or "").strip():
            return "BLOCKED_MISSING_MODEL", "grok.model is unset (model name is configurable; no assumed default)"
        src = str(self.api_key_source or "")
        key = ""
        if src.startswith("env:"):
            key = os.environ.get(src[4:], "") or ""
        elif src == "secret_store":
            try:
                from nexus_scalp.settings.secret_store import get_secret

                key = str(get_secret("grok_api_key") or "")
            except Exception:
                key = ""
        if not key.strip():
            return (
                "BLOCKED_MISSING_CREDENTIAL",
                f"no credential via {src or 'api_key_source unset'} — Grok integration stays BLOCKED (never fabricated)",
            )
        return "CONFIGURED", f"credential present via {src}"


# [EXPANDED] Telegram Notification Subsystem Settings Schema
class TelegramConfig(BaseModel):
    enabled: bool = True
    bot_token: str = ""
    admin_id: str = ""


class MT5MCPConfig(BaseModel):
    """MetaTrader 5 MCP transport (IMPL-F, MT5-PARITY-FORENSICS).

    Optional, additive, and OFF by default so an existing operator's config
    loads byte-identically with no `mcp:` key present. Enabling it does not
    change the active transport by itself — this section is consumed by
    callers that explicitly construct MCPMT5Adapter; the engine still boots
    on the native/remote adapters.
    """

    #: Disabled by default (missing capability before IMPL-F). Flip to true
    #: only where the local terminal bridge is running.
    enabled: bool = False
    #: Endpoint base URL. The empty default means "read NSE_MT5_MCP_URL from
    #: the environment / repo .env"; the MCP adapter itself applies the
    #: documented fallback when neither is set.
    url: str = ""
    #: Read-only contract: the MCP transport NEVER issues trade_* tools, so
    #: there is no key here for a trading mode. Surfaced explicitly so the
    #: intent is visible in the config schema rather than implicit.
    read_only: bool = True
    #: Per-call HTTP timeout for MCP tool reads (seconds).
    timeout_s: float = 60.0


class MT5Config(BaseModel):
    account: int | None = None
    password: str | None = None
    server: str | None = None
    timeout_ms: int = 5000
    retries: int = 3
    path: str | None = None
    portable_mode: bool = False
    #: IMPL-F: the read-only MCP transport section. Optional and disabled by
    #: default; absent from an existing operator's YAML = no behavior change.
    mcp: MT5MCPConfig | None = None


class ModelConfig(BaseModel):
    confidence_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    feature_schema_version: str = "v1.0"
    model_artifact_path: str = "artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt"
    #: TASK-01-60D-LIQUIDITY explicit switch. False (default) -> EXACTLY the
    #: existing 50D behavior; True -> the 60D liquidity feature layer is
    #: available to candidate pipelines. The switch NEVER silently alters
    #: schema expectations: enabled input schemas are explicitly 60D
    #: (scalp_liquidity_v1) and manifests record feature_dimension=60.
    #: BUG-185 P3: default is now True — the production contract is the 70D
    #: scalp_v3 champion (Base|News|Liquidity); the governor's causal snapshot
    #: must be VALID for 70D records/inference. 50D is legacy; explicit config
    #: (live.yaml / runtime settings DB) can still override.
    liquidity_features_enabled: bool = False


class AlgoConfig(BaseModel):
    #: EXIT-POLICY v2: adaptive (R + ATR + cost + regime aware) breakeven and
    #: partial de-risk ladder. Default ON — the legacy flat-$15/0.15R trigger
    #: moved the stop to entry far too early and scratched winners.
    exit_policy_v2_enabled: bool = Field(default=True)
    atr_sl_buffer_multiplier: float = Field(default=1.5, ge=0.5, le=4.0)
    min_risk_reward_ratio: float = Field(default=1.8, ge=1.0, le=5.0)
    min_rr_high_confidence: float = Field(default=1.2, ge=0.5, le=5.0)
    high_confidence_threshold: float = Field(default=0.95, ge=0.5, le=1.0)
    ai_zone_confidence_threshold: float = Field(default=0.60, ge=0.50, le=0.99)
    fvg_mitigation_sensitivity: float = Field(default=0.5, ge=0.1, le=1.0)
    order_block_lookback_bars: int = Field(default=30, ge=10, le=100)
    #: Minimum price distance a PENDING order (limit/stop) must keep from the
    #: market for the symbol. This is the broker's STOPS_LEVEL expressed by the
    #: execution adapter; the risk engine already rejects anything closer. The
    #: candidate generator must honour the SAME floor when it clamps an entry
    #: toward the market, otherwise every clamped proposal is generated only to
    #: be rejected one layer later — a rejection storm that yields zero trades.
    #: Sourced per-symbol at runtime; this default is the 2-digit XAUUSD value.
    min_pending_stop_distance: float = Field(default=0.12, gt=0.0, le=10.0)
    ai_flip_relative_bias_threshold: float = Field(default=0.60, ge=0.51, le=0.85)
    ai_flip_min_delta: float = Field(default=0.10, ge=0.02, le=0.30)

    # BUG-249 & TASK-AUDREV-C3 spread gates: max spread as fraction of M1 ATR,
    # fraction of candidate TP distance, and session percentile threshold.
    max_spread_atr_ratio: float = Field(default=0.18, ge=0.0, le=1.0)
    max_spread_pct_of_tp: float = Field(default=0.15, ge=0.0, le=1.0)
    spread_session_percentile: float = Field(default=70.0, ge=50.0, le=99.0)
    spread_session_gate_enabled: bool = True

    # State Machine & Hysteresis
    min_confirmation_duration: float = Field(default=2.5, ge=0.0, le=60.0)
    min_observation_count: int = Field(default=10, ge=1, le=200)

    # BUG-TDF-Q2: max age (seconds) of a REUSED regime state (BUG-169
    # duplicate-tick path) before the tick-freshness guard alarms.
    # Generous default: normal duplicate reuse spans only seconds.
    regime_state_max_age_sec: float = Field(default=300.0, ge=1.0, le=86400.0)

    # Recovery Manager Parameters
    recovery_budget_pct_of_r: float = Field(default=0.50, ge=0.05, le=1.0)
    min_recovery_horizon_sec: float = Field(default=30.0, ge=5.0, le=300.0)
    max_recovery_horizon_sec: float = Field(default=600.0, ge=60.0, le=3600.0)
    default_recovery_horizon_sec: float = Field(default=180.0, ge=10.0, le=1200.0)

    # Adaptive Weight Settings for Decision Engine
    w_profit_retention: float = Field(default=0.30, ge=0.0, le=1.0)
    w_pnl_trajectory: float = Field(default=0.15, ge=0.0, le=1.0)
    w_drawdown_velocity: float = Field(default=0.15, ge=0.0, le=1.0)
    w_market_reversal: float = Field(default=0.20, ge=0.0, le=1.0)
    w_recovery_probability: float = Field(default=0.10, ge=0.0, le=1.0)
    w_hold_score: float = Field(default=0.10, ge=0.0, le=1.0)

    # TASK-EXIT-SEPARATION (A8): exit-policy config fields. Defaults preserve
    # the current module constants byte-for-byte (no threshold tuning).
    #: Giveback protection arming threshold in R (module fallback 0.50).
    giveback_arm_r: float = Field(default=0.50, gt=0.0, le=10.0)
    #: ATR trailing-stop distance multiplier (module fallback 1.15).
    trail_atr_multiplier: float = Field(default=1.15, gt=0.0, le=10.0)
    #: TASK-EXIT-SEPARATION (c): AI direction-flip exit (close + fast
    #: reversal). SUSPENDED by default (fail-safe): the deterministic
    #: protection chain (giveback / breakeven / trailing) remains the only
    #: exit authority. Read LIVE from algo_config on every evaluation.
    ai_flip_exit_enabled: bool = False


class ForensicReportConfig(BaseModel):
    """TASK-12: periodic forensic Telegram report (bounded, dedup, config-driven).

    Mirrors the shape read by nexus_scalp.forensics.telegram_report /
    experience_gap (raw-YAML sections). Optional — disabled by default.
    """

    enabled: bool = False
    interval_sec: int = 21600
    minimum_severity: str = "WARNING"
    aggregation_window_sec: int = 3600
    experience_gap: dict[str, float] = Field(default_factory=dict)


class RetentionsConfig(BaseModel):
    """TASK-22: retention windows consumed by the runtime hygiene engine."""

    telemetry_days: int = 7
    cache_hours: int = 24
    failed_jobs_days: int = 14
    audit_days: int = 0  # 0 = unlimited (financial truth is never purged)


class DatabaseHygieneConfig(BaseModel):
    """TASK-22: runtime database hygiene engine (continuous, config-driven).

    Mirrors the `database_hygiene` YAML section. The hygiene worker itself
    remains AUDIT_ONLY/safe-clean by construction (TASK-11 contract); this
    config only drives the SCHEDULER cadence, cycle depth, and reporting.
    """

    enabled: bool = True
    interval_minutes: int = 30
    deep_maintenance_interval_hours: int = 6
    aggressive_cleanup: bool = False
    dry_run: bool = True
    apply_deletes: bool = False
    batch_size: int = 200
    telegram_report: bool = True
    telegram_min_interval_sec: int = 3600
    retention: RetentionsConfig = RetentionsConfig()


class FreshnessConfig(BaseModel):
    """NEXUS-LIVE-INFERENCE-FROZEN-STATE-G29: live-freshness truth model.

    Drives the per-stage STALE threshold (seconds). A stage whose last
    successful update is older than `max_age_sec` is reported STALE,
    independent of process uptime / state_version / HTTP 200. Conservative
    default (30s) because the live path is expected to refresh on every tick;
    QA asserts against this value (see tests).
    """

    enabled: bool = True
    max_age_sec: float = 30.0


class PaperDataConfig(BaseModel):
    """BUG-266 (audit K2): PAPER market-data substrate selection.

    The paper adapter ships two explicit modes (P0 phase 4, a5f38467):
      * ``SYNTHETIC`` (default) — AR(1) random walk around the per-instrument
        seed. Deterministic, CI-friendly, but a FICTIONAL world: experience
        learned here carries synthetic distribution statistics.
      * ``REPLAY`` — the REAL historical chronology (dataset cache preferred,
        committed ``data/raw`` M1 export as fallback), attached via
        :func:`nexus_scalp.adapters.paper.paper_data.build_paper_adapter`.

    The shipped REPLAY mode had no construction path until this section was
    wired into every PAPER boot/re-alignment site, so real-market paper
    training was impossible in production regardless of configuration.

    BOOT-TIME ONLY by design: changing the data substrate mid-session would
    cross the BUG-232 cross-mode invalidation contract (bars, price caches and
    proposals are derived from the old stream), so this block is intentionally
    NOT part of the runtime-config snapshot — a change requires a restart.
    """

    mode: str = "SYNTHETIC"
    #: Preferred REPLAY source: an ``MT5TickDataset`` cache id
    #: (fingerprint-verified ticks/bars with full provenance).
    dataset_id: str = ""
    #: Allow the committed real M1 bar export when no dataset_id is supplied.
    allow_raw_fallback: bool = True
    #: Raw-bars fallback path (parquet preferred, legacy CSV honored). This is
    #: the file ``nexus data-fetch`` writes, so it is the canonical default:
    #: ``data/raw/XAUUSD_M1.parquet``. A relative path that is not found
    #: relative to CWD is retried relative to the repo root; an absolute path
    #: is always used as given.
    raw_bars_path: str = "data/raw/XAUUSD_M1.parquet"


class AppConfig(BaseSettings):
    """
    Root application settings holding configuration sections.
    """

    model_config = SettingsConfigDict(
        env_prefix="NSE_",
        env_nested_delimiter="__",
        case_sensitive=False,
    )

    execution: ExecutionConfig = ExecutionConfig()
    risk: RiskConfig = RiskConfig()
    # SECTION 1 (2026-12-22): Grok (xAI) strategy-research configuration.
    grok: GrokConfig = GrokConfig()
    #: BUG-266 (audit K2): PAPER market-data substrate (SYNTHETIC default /
    #: REPLAY over real recorded data). BOOT-TIME ONLY — deliberately not part
    #: of the runtime-config snapshot (see PaperDataConfig docstring).
    paper_data: PaperDataConfig = PaperDataConfig()
    # [EXPANDED] Telegram Section
    telegram: TelegramConfig = TelegramConfig()
    mt5: MT5Config = MT5Config()
    model: ModelConfig = ModelConfig()
    algo: AlgoConfig = AlgoConfig()
    # PHASE 12: NEWS INTELLIGENCE (optional; disabled by default via NewsConfig.enabled)
    news: NewsConfig | None = None
    # BUG-061: CANDLE INTELLIGENCE (local candle-close gate; isolated DB)
    candle_intel: CandleIntelligenceConfig | None = None
    # TASK-12: FORENSIC REPORTING (periodic Telegram safety-net reports; optional)
    forensic_report: ForensicReportConfig | None = None
    # TASK-22: DATABASE HYGIENE (continuous runtime cleanup; optional)
    database_hygiene: DatabaseHygieneConfig | None = None
    # STORAGE POLICY (2026-09-09 disk-hygiene pass): logs/updates/backup
    # lifecycle control. Optional section — absent YAML = safe defaults.
    storage: StorageConfig | None = None
    # NEXUS-LIVE-INFERENCE-FROZEN-STATE-G29: live-freshness truth model
    freshness: FreshnessConfig = FreshnessConfig()
    # LEARNING-LOOP: config-driven retrain/shadow/promotion triggers — ALL
    # disabled by default (fail-closed; see model_lifecycle.learning_config).
    learning: LearningConfig | None = None

    #: SECTION 1 (2026-12-22, D3): which YAML file this config was loaded
    #: from (private: never part of the settings schema, never persisted).
    _yaml_path: Path | None = None

    @classmethod
    def load_from_yaml(cls, yaml_path: Path) -> "AppConfig":
        """
        Constructs AppConfig instance by combining a YAML file with environment variables.
        """
        if not yaml_path.exists():
            raise FileNotFoundError(f"Config file not found at: {yaml_path}")

        with open(yaml_path, encoding="utf-8") as f:
            raw_data: dict[str, Any] = yaml.safe_load(f) or {}

        # SECTION 1 (2026-12-22): NSE_-prefixed environment variables MUST
        # override YAML values (the documented precedence). pydantic-settings
        # gives explicit init kwargs priority over env, so conflicting YAML
        # keys are dropped here and let the env source fill them — the value
        # still flows through the same validators.
        for env_key in list(os.environ):
            if not env_key.startswith("NSE_"):
                continue
            parts = env_key[4:].lower().split("__")
            node: dict[str, Any] = raw_data
            for part in parts[:-1]:
                nxt = node.get(part)
                if not isinstance(nxt, dict):
                    break  # YAML has no such subtree — nothing to drop
                node = nxt
            else:
                node.pop(parts[-1], None)  # let the env source fill this key

        cfg = cls(**raw_data)
        cfg._yaml_path = Path(yaml_path)
        # PROGRAM AUDIT PHASE 2 (2026-12-24, owner order): the owner-approved
        # risk mandate is authoritative. YAML values AND NSE_ environment
        # overrides flow through this constructor into config.risk, which
        # feeds the real RiskEngine — so the mandate is enforced HERE, at
        # ingestion: any value looser than the resolved mandate fails closed
        # to the mandate value and the rejection is journaled + logged with
        # source/timestamp/reason/actor (configuration/mandate_guard.py).
        # If enforcement itself cannot run the config is REFUSED (the import and
        # call below are deliberately NOT wrapped in a swallow-all except).
        from nexus_scalp.configuration.mandate_guard import enforce_app_config_risk

        enforce_app_config_risk(cfg, source="YAML_BOOTSTRAP", actor="config_loader")
        return cfg
