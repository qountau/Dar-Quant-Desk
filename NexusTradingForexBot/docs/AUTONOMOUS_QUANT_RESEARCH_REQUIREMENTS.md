# Permanent Requirement — Autonomous Quant Research and Learning Engine

Status: **approved architectural requirement; not implemented in this milestone**. The approved mandate stores this requirement in `configs/dar_quant_desk_mandate.yaml`. Per the user's sequencing instruction, complete mandate enforcement and execution authorization first, then implement this as a working subsystem after verified real MT5 market/history integration. This record is not a claim that a research engine exists.

## Required pipeline

Scheduled local research cycles must scan actual approved broker data, create documented hypotheses, formalize versioned deterministic strategies, run budgeted experiments, diagnose failures, generate controlled child candidates, apply walk-forward/out-of-sample validation, run independent challenges, then observe eligible candidates against real live bid/ask prices in shadow. Promotion is explicit and versioned; passing a backtest never activates a strategy.

No production research input may be invented. Historical gaps, missing tick sequencing, unknown spread/commission/slippage/swap, stale calendars and insufficient samples stay explicit blockers. M1 candles may screen scalping ideas, but final scalp qualification requires actual historical bid/ask tick replay or a documented insufficient-evidence verdict.

## Data separation and overfit protections

- **Development:** mutable data allowed for idea/parameter work.
- **Rolling validation:** chronological 12-month development / following 3-month forward windows when sufficient real data exists; roll forward and account for overlapping trade horizons.
- **Sealed final holdout:** inaccessible to strategy development; every access logged. If results influence a strategy change, retire that holdout from independent assessment and obtain a genuinely new period.
- Track each dataset hash/version, strategy version, code version, parameter set, data split and every trial.
- Run PBO/CSCV when statistically appropriate; random row shuffles are not a substitute for time-aware validation.
- Initial overnight search budget: no more than 50 parameter variants per batch without approval.

## Versioning, diagnostics and promotion

Preserve parent-child strategy history and every failure. Change one controlled factor at a time where feasible; compare competing versions on identical data and baselines. Failure diagnoses must include evidence, sample counts and statistics and label each cause `ESTABLISHED`, `SUPPORTED`, `POSSIBLE` or `UNKNOWN`; losses alone do not establish a cause.

Required lifecycle: `DISCOVERED → HYPOTHESIS → DEVELOPMENT → BACKTESTING → DIAGNOSIS → IMPROVEMENT → WALK_FORWARD_VALIDATION → OUT_OF_SAMPLE_VALIDATION → INDEPENDENT_CHALLENGE → SHADOW_OBSERVATION → APPROVED_FOR_LIVE → ACTIVE`, with `SUSPENDED` and `RETIRED` transitions recorded. No skipped required stage; no agent may approve its own strategy; every seven-gate failure prevents promotion.

Candidate improvement can propose entry/exit, stop/target, regime/session/volatility/spread/momentum filters, management and instrument suitability changes. It cannot change risk limits, write live execution code, submit broker orders, overwrite history, or silently replace an active version.

## Evidence and reporting

Each experiment records actual sample counts; win/loss rates; average win/loss in R; expectancy; profit factor; net performance; drawdown; holding time; spread/commission/slippage/swap contribution; consecutive losses; confidence intervals; results by pair/session/regime/direction; out-of-sample and parameter stability; Monte Carlo and PBO assessment where applicable; and the actual final status. Reports include failed candidates and exact variant counts. Zero qualified strategies is a correct result.

## Future test requirements

Automated tests must cover data leakage, holdout access/audit/retirement, chronological splits, reproducibility, parameter budget, duplicate experiment suppression, strategy parent-child integrity, failed-strategy retention, diagnostic evidence/sample-size requirements, promotion stage ordering, independent challenge, shadow-vs-fill distinctions, and prohibition on research code accessing execution credentials/order APIs.

## Milestone boundary

Do not divert the current Milestone 1 (mandate/runtime enforcement and execution authorization). The research scheduler, backtester, diagnosis/improvement, PBO/CSCV and research database are future build tasks once verified broker historical and tick data can be ingested. Actual Windows data sufficiency and tick replay remain unverified until the user's local MT5 terminal is tested.
