# Risk Mandate Reconciliation (2026-12-21, mandate §8)

Rule applied: **"Do not silently relax stricter active restrictions."** Where
the owner mandate and the repo config disagree, the STRICTER value stays
active until the owner explicitly signs off on the looser one. Nothing is
relaxed silently — every delta is listed here.

| Limit | Owner mandate (§8) | Repo before | ACTIVE now | Direction | Note |
|---|---|---|---|---|---|
| Risk per trade | 0.25% | 0.5% (base.yaml) | **0.25%** | mandate stricter → adopted | code consts already 0.25% |
| Max daily loss | 1% | enforced in code (daily-loss gate) | **1%** | unchanged | base.yaml has no key; code is authority |
| Max overall drawdown | 5% | 2.0% (base.yaml `max_account_drawdown_pct`) | **2.0%** | repo STRICTER → kept | owner sign-off required to loosen to 5% |
| Aggregate open risk | 0.75% | enforced in code | **0.75%** | unchanged | code authority |
| Max effective leverage | 2x | enforced in code | **2x** | unchanged | code authority |
| Max simultaneous positions | 3 | 1 (`max_concurrent_positions`) + `MAX_TOTAL_EXPOSURE=1` | **1** | repo STRICTER → kept | owner sign-off required to loosen to 3 (RGC-001 1-vs-3 question still open) |
| Max new entries / EAT day | 10,000 | 6/day (code, stricter) | **6/day** | repo STRICTER → kept | owner sign-off to loosen |
| Max entries / instrument / EAT day | 30 | 2/instrument (code, stricter) | **2/instrument** | repo STRICTER → kept | owner sign-off to loosen |
| Timezone | Africa/Dar_es_Salaam | Africa/Dar_es_Salaam | **Africa/Dar_es_Salaam** | identical | — |

## Effective-settings layering (why base.yaml alone may not decide)
The runtime reads: `configs/base.yaml` → rehydrated runtime snapshot
(settings DB, `runtime_config`) → UI toggles. The snapshot WINS (BUG-132
contract). Operators must verify the EFFECTIVE values at
`GET /api/status` (risk section) after any change — the UI save path is the
supported way to change runtime values.

## Owner decisions requested (two-line answers)
1. Drawdown: keep 2.0% (recommended) or sign off mandate 5%?
2. Positions/exposure: keep 1 (recommended) or sign off mandate 3
   (`max_concurrent_positions=3` + `MAX_TOTAL_EXPOSURE=3`, one-line revert)?
3. Entry caps: keep 6/day + 2/instrument (recommended) or sign off
   10,000/day + 30/instrument?

No agent, strategy, or model code may change any of these values (mandate §8).
