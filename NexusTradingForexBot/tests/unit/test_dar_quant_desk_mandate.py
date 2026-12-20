from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest
import yaml

from nexus_scalp.configuration.config import AppConfig, ExecutionConfig

ROOT = Path(__file__).resolve().parents[2]
MANDATE_PATH = ROOT / "configs/dar_quant_desk_mandate.yaml"
RUNTIME_CONFIG_PATH = ROOT / "configs/dar_quant_desk_runtime.yaml"


def test_mandate_persists_user_approved_limits_and_defaults_read_only() -> None:
    mandate = yaml.safe_load(MANDATE_PATH.read_text(encoding="utf-8"))
    assert mandate["project"]["name"] == "Dar Quant Desk"
    assert mandate["project"]["timezone"] == "Africa/Dar_es_Salaam"
    assert mandate["execution"]["initial_mode"] == "READ_ONLY"
    assert mandate["execution"]["live_execution_enabled"] is False
    assert mandate["execution"]["live_execution_armed_on_start"] is False
    assert mandate["risk"]["risk_per_trade_equity_pct"] == 0.25
    assert mandate["risk"]["maximum_daily_loss_equity_pct"] == 1.0
    assert mandate["risk"]["maximum_overall_drawdown_equity_pct"] == 5.0
    assert mandate["risk"]["daily_loss_includes_realized_and_floating_pnl"] is True
    assert mandate["risk"]["daily_loss_includes_trading_costs"] is True
    assert mandate["risk"]["daily_reset_timezone"] == "Africa/Dar_es_Salaam"
    assert mandate["risk"]["maximum_aggregate_open_risk_equity_pct"] == 0.75
    assert mandate["risk"]["maximum_effective_portfolio_leverage"] == 2.0
    assert mandate["risk"]["maximum_simultaneous_positions"] == 3
    assert mandate["risk"]["maximum_new_trades_per_eat_day"] == 6
    assert mandate["risk"]["maximum_entries_per_instrument_per_eat_day"] == 2


def test_mandate_contains_requested_forex_universe_and_gold_is_opt_in() -> None:
    mandate = yaml.safe_load(MANDATE_PATH.read_text(encoding="utf-8"))
    assert set(mandate["markets"]["required_forex_pairs"]) == {
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "AUDUSD",
        "USDCAD",
        "NZDUSD",
        "GBPJPY",
        "EURJPY",
    }
    assert mandate["markets"]["optional_instruments"]["XAUUSD"]["enabled"] is False
    assert (
        mandate["markets"]["optional_instruments"]["XAUUSD"][
            "activation_requires_independent_strategy_validation"
        ]
        is True
    )


def test_mandate_has_no_inline_secret_values() -> None:
    mandate = yaml.safe_load(MANDATE_PATH.read_text(encoding="utf-8"))

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                normalized = str(key).casefold()
                assert not any(
                    token in normalized for token in ("password", "api_key", "secret_value")
                )
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(mandate)


def test_runtime_config_loads_shadow_and_binds_authorization_to_mandate_hash() -> None:
    cfg = AppConfig.load_from_yaml(RUNTIME_CONFIG_PATH)
    expected_digest = sha256(MANDATE_PATH.read_bytes()).hexdigest()
    assert cfg.execution.mode.value == "SHADOW"
    assert cfg.execution.require_local_authorization is True
    assert cfg.execution.live_arming_enabled is False
    assert cfg.execution.authorization_mandate_digest == expected_digest
    assert cfg.execution.enabled_symbols == [
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "AUDUSD",
        "USDCAD",
        "NZDUSD",
        "GBPJPY",
        "EURJPY",
    ]
    assert cfg.risk.risk_per_trade_pct == 0.25
    assert cfg.risk.max_account_drawdown_pct == 5.0
    assert cfg.risk.max_concurrent_positions == 3
    assert cfg.risk.daily_loss_budget_pct == 1.0
    assert cfg.risk.max_aggregate_open_risk_pct == 0.75
    assert cfg.risk.max_effective_portfolio_leverage == 2.0
    assert cfg.risk.max_entries_per_eat_day == 6
    assert cfg.risk.max_entries_per_symbol_per_eat_day == 2
    assert cfg.risk.risk_day_timezone == "Africa/Dar_es_Salaam"
    assert cfg.risk.strict_daily_baseline is True
    assert cfg.risk.allow_min_lot_risk_override is False


def test_execution_config_requires_a_valid_mandate_digest_when_auth_is_required() -> None:
    with pytest.raises(ValueError, match="authorization_mandate_digest"):
        ExecutionConfig(require_local_authorization=True)
    valid = "a" * 64
    cfg = ExecutionConfig(
        require_local_authorization=True,
        authorization_mandate_digest=valid,
    )
    assert cfg.authorization_mandate_digest == valid


def test_autonomous_research_remains_a_permanent_later_milestone() -> None:
    mandate = yaml.safe_load(MANDATE_PATH.read_text(encoding="utf-8"))
    research = mandate["research"]["autonomous_learning_engine"]
    assert research["permanent_requirement"] is True
    assert (
        research["implementation_stage"] == "after_mandate_enforcement_and_execution_authorization"
    )
    assert research["initial_max_variants_per_batch"] == 50
    assert research["scalping_final_qualification_requires_bid_ask_tick_replay"] is True
    assert research["protected_data_stages"] == [
        "DEVELOPMENT",
        "ROLLING_VALIDATION",
        "SEALED_FINAL_HOLDOUT",
    ]
