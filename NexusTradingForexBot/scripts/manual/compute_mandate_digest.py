#!/usr/bin/env python3
"""D-O1 — owner mandate-digest computation tool (FOR OWNER INSPECTION).

The production code (execution/local_authorization.py) treats
`execution.authorization_mandate_digest` as an OPAQUE 64-hex SHA-256 value
that only the owner may supply and present at arming time. This tool defines
the EXACT canonical payload, serialization and digest computation so the
owner can reproduce the value locally and decide whether to adopt it.

NOTHING is installed or approved by running this tool: it only PRINTS the
payload and its SHA-256. The digest becomes effective only when the OWNER
writes it into `execution.authorization_mandate_digest` in their own
configuration AND sets `execution.require_local_authorization: true`.

Usage:  python3 scripts/manual/compute_mandate_digest.py [--json]

Canonical payload v1 — every field, in this exact order, serialized as
canonical JSON (UTF-8, sorted keys, separators (',', ':'), no whitespace,
no trailing newline) then SHA-256, lowercase hex:

  mandate_version                     "1"
  owner                               "DAR_QUANT_DESK_OWNER"
  phrase_approve_account              "APPROVE DAR QUANT ACCOUNT"
  phrase_arm_live                     "ARM LIVE"
  risk_per_trade_pct                  from APPROVED_TABLE (0.25)
  daily_loss_budget_pct               (1.0)
  max_account_drawdown_pct            (5.0)
  max_aggregate_open_risk_pct         (0.75)
  max_effective_portfolio_leverage    (2.0)
  max_concurrent_positions            (3)
  max_entries_per_symbol_per_eat_day  (30)
  max_entries_per_eat_day             (10000)
  risk_day_timezone                   "Africa/Dar_es_Salaam"
  minimum_lot_must_not_override_risk_limit  true (mandate YAML)
  required_confirmation               "ARM LIVE"

What the digest AUTHORIZES when configured + presented at arming:
  binding live arming to THIS exact mandate + the locally approved account
  fingerprint + the typed phrases — i.e., the process-local
  LiveExecutionAuthorization may transition READ_ONLY -> LIVE_ARMED.

What it does NOT authorize: nothing else. It does not place orders, change
risk limits (the mandate guard still enforces them), bypass PAPER/SHADOW
boundaries, persist arming across restart (authorization is process-local,
armed_on_start=False), or arm an unapproved/changed account.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from nexus_scalp.configuration.mandate import (  # noqa: E402
    APPROVED_TABLE,
    load_mandate_yaml_risk,
)


def canonical_payload() -> dict:
    yaml_block = load_mandate_yaml_risk()
    payload = {
        "mandate_version": "1",
        "owner": "DAR_QUANT_DESK_OWNER",
        "phrase_approve_account": "APPROVE DAR QUANT ACCOUNT",
        "phrase_arm_live": "ARM LIVE",
        "risk_per_trade_pct": float(APPROVED_TABLE["risk_per_trade_pct"]),
        "daily_loss_budget_pct": float(APPROVED_TABLE["daily_loss_budget_pct"]),
        "max_account_drawdown_pct": float(APPROVED_TABLE["max_account_drawdown_pct"]),
        "max_aggregate_open_risk_pct": float(APPROVED_TABLE["max_aggregate_open_risk_pct"]),
        "max_effective_portfolio_leverage": float(
            APPROVED_TABLE["max_effective_portfolio_leverage"]
        ),
        "max_concurrent_positions": int(APPROVED_TABLE["max_concurrent_positions"]),
        "max_entries_per_symbol_per_eat_day": int(
            APPROVED_TABLE["max_entries_per_symbol_per_eat_day"]
        ),
        "max_entries_per_eat_day": int(APPROVED_TABLE["max_entries_per_eat_day"]),
        "risk_day_timezone": str(APPROVED_TABLE["risk_day_timezone"]),
        "minimum_lot_must_not_override_risk_limit": True,
        "required_confirmation": "ARM LIVE",
        # recorded for owner inspection — NOT part of the digest input:
    }
    return payload


def main() -> None:
    payload = canonical_payload()
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    yaml_block = load_mandate_yaml_risk()
    if "--json" in sys.argv:
        print(json.dumps({"payload": payload, "canonical": canonical, "sha256": digest}, indent=2))
        return
    print("=== CANONICAL MANDATE PAYLOAD v1 (exact digest input) ===")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    print("\n=== CANONICAL SERIALIZATION (UTF-8, sorted keys, compact) ===")
    print(canonical)
    print("\n=== SHA-256 (lowercase hex) — LOCALLY REPRODUCIBLE CANDIDATE DIGEST ===")
    print(digest)
    print("\n=== owner mandate-YAML values read from YOUR file (inspection) ===")
    print(json.dumps(yaml_block, indent=2))
    print(
        "\nTHIS IS A CANDIDATE FOR OWNER INSPECTION ONLY. Nothing was installed.\n"
        "Adoption procedure (owner only):\n"
        " 1. Inspect the payload above; confirm every field matches your intent.\n"
        " 2. Recompute yourself: python3 scripts/manual/compute_mandate_digest.py\n"
        " 3. If approved, write the digest into execution.authorization_mandate_digest\n"
        "    and set execution.require_local_authorization: true in YOUR config.\n"
        " 4. At runtime: approve the account (typed phrase 'APPROVE DAR QUANT\n"
        "    ACCOUNT'), then arm with the digest + typed phrase 'ARM LIVE'."
    )


if __name__ == "__main__":
    main()
