# Change provenance (Phase A, 2026-12-25)
- The git repository root is `/home/user/Dar-Quant-Desk`; the bot lives in
  `NexusTradingForexBot/`. HEAD `c214c77` at audit start AND now — no commits.
- At the START of the audit program the working tree ALREADY carried
  uncommitted modifications relative to c214c77 (documented in the S00-S02
  baseline registers). The audit program then added its own repairs.
- Audit-program-owned changes: `docs/audit/**`, the section/phase test files,
  `configuration/mandate_guard.py` (+config/runtime_config edits),
  `settings/service.py`, `web/server.py`, `web/diagnostics_state_routes.py`,
  `configs/live.yaml` (local, gitignored), plus the per-section repairs listed
  in each `docs/audit/sectionNN/defects_and_repairs.md` register.
- Files NOT touched by the audit program but showing M status predate it
  (present at the S00 baseline) — e.g. gateway/, adapters/, agents/ modules.
  The exact per-file attribution is derivable from `git diff` vs the baseline
  registers; nothing was reset or discarded.
- State protection artifacts: `git_status_short_2026-12-25.txt` (132 lines),
  `working_tree_manifest_2026-12-25.txt` (per-file sha256),
  `critical_artifact_hashes_2026-12-25.txt` (configs + settings DB + registers).
- `configs/live.yaml` preserved at sha256
  20d8e5ebcd76a5817a81d368f98a4ec4d8ffae5c99e77af8d4b6e406ce67743e (mandate-
  compliant, mode PAPER) — copied to state_protection/live_yaml_backup.yaml.
