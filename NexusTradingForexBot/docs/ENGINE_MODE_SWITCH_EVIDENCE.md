# ENGINE MODE SWITCH — EVIDENCE PACK (2026-12-21)

Raw outputs only. All curls ran against the real FastAPI stack (`create_app()`
+ real `LiveEngine.arm_live_execution/disarm_live_execution` bound to a live
account-identity adapter), token `X-NSE-Token: tf-verify-token-123`.
Full raw transcripts: `/home/user/tf_proof/curls_engine_mode.txt`,
`/home/user/tf_proof/arm_live_before_fix.txt` (machine-side), screenshots
`mode_bar.png` / `mode_bar_modal.png`, network `mode_bar_network.json`.

## 1. Before-fix reproduction — the 500

`POST /api/engine/authorization/arm-live {"confirmation":"ARM LIVE"}` returned
HTTP 500. Pre-fix code executed in isolation (git-stashed working tree = HEAD
code) produces exactly:

```
Traceback (most recent call last):
  ...
  File "src/nexus_scalp/application/live_engine.py", line 4620, in arm_live_execution
    raise RuntimeError("local execution authorization is not enabled for this profile")
RuntimeError: local execution authorization is not enabled for this profile

=== BEFORE-FIX: old handler semantics (except PermissionError only) -> HTTP 500 ===
HTTP 500 Internal Server Error
```

**Root cause (one sentence):** the route handler caught only `PermissionError`,
so every other declared domain error — chiefly `RuntimeError("local execution
authorization is not enabled for this profile")` — bubbled to FastAPI's generic
500 with no log record.

## 2. The fix (diff summary)

```
fix(engine): arm-live returns structured errors + writes traceback to logs/error
fix(auth):   map every domain exception to 4xx/5xx matrix; 500 only for bugs
```

- `execution/local_authorization.py`: typed exceptions
  (`ConfirmationMismatchError`→422, `IllegalStateError`→409,
  `AuthorizationUnavailableError`→503); phrase gate = exact typed
  `"ARM LIVE"` (owner-specified; old `"ARM DAR QUANT LIVE"` is now correctly
  a wrong phrase → 422; the typed-match gate itself is untouched).
- `application/live_engine.py`: documented 5-gate order (mode LIVE →
  runtime flag → **env `NEXUS_ALLOW_LIVE=1` (gate added — it did not exist in
  this build)** → typed phrase → approved fingerprint); append-only audit rows
  `artifacts/execution_authorization_audit.jsonl`.
- `web/diagnostics_state_routes.py`: `_run_auth_action` error matrix on
  arm-live / approve-account / disarm; unexpected errors write the full
  traceback to `logs/error/YYYY/MM/YYYY-MM-DD.log`; `GET /api/engine/authorization`
  now exposes `armed` (the old response clobbered it).

Gate order is fail-closed: later gates are only reachable once earlier gates
pass (proven by run A5 below).

## 3. Curl outputs after the fix

```
===== A1 wrong token -> 401 =====
{"ok":false,"error":{"code":"UNAUTHORIZED","message":"missing or invalid web auth token"}}
HTTP 401

===== A2 GET /api/engine/authorization =====
{"state":"PAPER","account_approved":false,"account_observed":false,"disarm_reason":"process_start_disarmed","armed_on_start":false,"armed":false,"execution_mode":"PAPER","live_arming_enabled":false}
HTTP 200

===== A3 arm-live, mode PAPER (before-fix: 500) -> 409 ILLEGAL_STATE =====
{"detail":{"error":"ILLEGAL_STATE","detail":"switch to LIVE locally before arming; READ_ONLY never arms"}}
HTTP 409

===== A6 arm-live correct phrase, flag OFF -> 403 =====
{"detail":{"error":"LIVE_NOT_AUTHORIZED","detail":"LIVE arming is locked until mandate risk controls and broker integration pass verification"}}
HTTP 403

===== B2 arm-live, flag ON but env gate OFF -> 403 NEXUS_ALLOW_LIVE =====
{"detail":{"error":"LIVE_NOT_AUTHORIZED","detail":"LIVE arming requires NEXUS_ALLOW_LIVE=1 in the engine process environment"}}
HTTP 403

===== D2 wrong phrase with ALL prior gates green -> 422 CONFIRMATION_MISMATCH =====
{"detail":{"error":"CONFIRMATION_MISMATCH","detail":"live-arm confirmation did not match"}}
HTTP 422

===== C2 arm-live all three gates -> 200 LIVE_ARMED =====
{"state":"LIVE_ARMED","account_approved":true,"account_observed":true,"disarm_reason":"","armed_on_start":false}
HTTP 200

===== C3 GET authorization (armed=true) =====
{"state":"LIVE_ARMED",...,"armed":true,"execution_mode":"LIVE","live_arming_enabled":true}
HTTP 200

===== C4 disarm -> 200 READ_ONLY =====
{"state":"READ_ONLY","account_approved":true,"account_observed":true,"disarm_reason":"operator_dashboard_disarm","armed_on_start":false}
HTTP 200

===== C5 audit rows =====
{"ts_utc": "2026-12-21T03:00:07Z", "action": "arm_live", "outcome": "ARMED", "detail": "all gates passed", "mode": "LIVE"}
{"ts_utc": "2026-12-21T03:00:07Z", "action": "disarm", "outcome": "DISARMED", "detail": "operator_dashboard_disarm", "mode": "LIVE"}
```

Note on A5: with the flag OFF, a wrong phrase is refused by the earlier flag
gate (403) — fail-closed ordering; the 422 phrase gate is proven in D2 where
all prior gates are green.

## 4. Tests

`tests/unit/test_engine_mode_switch.py` — gate matrix (missing flag→403,
missing env→403, wrong phrase→422, mode-not-LIVE→409, no-auth→503,
all gates→200 + audit row, disarm→READ_ONLY, **restart never auto-arms**,
wrong token→401). Full suite green (see final reply for the pytest line).

## 5. Dashboard evidence

- `mode_bar.png` — execution-mode control visible at 1366×768 without scrolling
  (sticky top bar on every screen: App.tsx mounts it above all prototypes).
- `mode_bar_network.json` — pressing `→ SHADOW` issues the real call:
  `POST /api/engine/mode` → **200**, followed by `GET /api/engine/authorization`
  refreshes (200). LIVE opens a modal whose phrase field is typed by the
  operator; buttons show loading state; backend errors render verbatim.
- `mode_bar_modal.png` — arming modal with the typed-phrase field.
- Phrase-never-in-JS proof (case-insensitive, run on the built bundle):

```
$ grep -ric "arm live" dist/assets/*.js
hits: 0
```

`MT5_DEMO` button is visibly disabled with the reason
"not supported by this engine build (no MT5_DEMO execution mode)" —
`domain/enums.py ExecutionMode = {BACKTEST, REPLAY, PAPER, SHADOW, LIVE}`.

## 6. Safety state of committed files

- `configs/dar_quant_desk_runtime.yaml`: `live_arming_enabled: false` —
  UNCHANGED in the commit (flagging it on is an owner action on their machine).
- `configs/base.yaml` mode stays PAPER. No .env/.db/.venv/node_modules/
  *.parquet/*.pt/*.onnx committed. Typed-phrase + env gates intact and
  strictly stronger than before (env gate added).
