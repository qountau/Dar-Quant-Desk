# Integration Contract — Strategy Research Ingestion Feature

## Adapter Boundary

The package exposes two primary handoff points:

### ResearchHandoffAdapter.create_handoff(...)
Returns a dict containing at minimum:

- job_id
- strategy_id / strategy_version / fingerprint
- original_package_location / normalized_package_location
- research_hypothesis
- required_instruments / required_timeframes
- required_data
- current_validation_status
- provenance
- handoff_timestamp

### BacktestHandoffAdapter.create_handoff(...)
Returns a dict containing at minimum:

- job_id
- strategy_id / strategy_version / fingerprint
- required_backtesting_protocol (walk_forward, OOS locked, realistic costs, min_trades, regime, monte_carlo)
- cost_assumptions
- risk_interface
- authentic_data_required = true
- synthetic_data_forbidden_for_promotion = true
- backtest_status = "UNTESTED"

Arena AI must map these records onto the real project agents without changing the semantic guarantees.

## Status Lifecycle (enforced)

RESEARCH_CANDIDATE → IMPLEMENTATION_PENDING → IMPLEMENTATION_READY → BACKTEST_PENDING → …
Never transitions into CHAMPION / APPROVED_FOR_LIVE / LIVE_EXECUTION_ENABLED.

## Risk Mandate (immutable)

Carried in every package under `strategy_risk_interface`. Values are constants in the schema.
The feature never modifies them.
