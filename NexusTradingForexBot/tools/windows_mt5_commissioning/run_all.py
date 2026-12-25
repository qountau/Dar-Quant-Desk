#!/usr/bin/env python3
"""NexusTradingForexBot -- Windows MT5 commissioning orchestrator.

Runs the commissioning stages s00..s09 in order against the PRODUCTION
adapters and runtime seams, writing a self-contained evidence directory
(JSON + CSV + logs + manifest + readable report).

Usage (Windows, terminal logged into your MT5 DEMO account):
    python run_all.py --evidence ..\\..\\commissioning_evidence
Offline selftest (Linux/Windows, FIXTURE provenance, NEVER broker evidence):
    python run_all.py --selftest --evidence /tmp/nexus_commissioning_selftest
Optional bounded full-engine SHADOW soak (Windows only):
    python run_all.py --evidence <dir> --engine-soak-seconds 120
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from commissioning.adapter_factory import build_guarded_adapter
from commissioning.common import (
    EvidenceWriter,
    Provenance,
    assert_environment_safe,
    build_safe_config,
    redact_path,
)
from commissioning import (
    s00_preflight,
    s01_connectivity,
    s02_account_identity,
    s03_symbol_catalogue,
    s04_contract_specs,
    s05_ticks,
    s06_historical_bars,
    s07_universe_scanner,
    s08_shadow_pipeline,
    s08b_shadow_engine_soak,
    s09_report,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence", required=True, help="evidence output directory")
    ap.add_argument("--selftest", action="store_true",
                    help="offline FIXTURE selftest (never broker evidence)")
    ap.add_argument("--per-class", type=int, default=3,
                    help="representative symbols per asset class (s05/s06/s08)")
    ap.add_argument("--full-universe", action="store_true",
                    help="tick-test every fully-tradable broker symbol (s05)")
    ap.add_argument("--engine-soak-seconds", type=int, default=0,
                    help="optional bounded full-engine SHADOW soak (Windows only, max 900)")
    ap.add_argument("--stop-on-fail", action="store_true",
                    help="stop at the first FAIL stage")
    args = ap.parse_args()

    assert_environment_safe()
    evidence_dir = Path(args.evidence).expanduser().resolve()
    writer = EvidenceWriter(evidence_dir)
    # Keep every runtime side-file inside the evidence directory (never in
    # the package directory): scanner registry cache + mandate rejection log.
    import os as _os

    _os.environ.setdefault("NEXUS_SCANNER_REGISTRY", str(evidence_dir / "logs" / "scanner_registry.json"))
    _os.environ.setdefault("NEXUS_MANDATE_REJECTION_LOG", str(evidence_dir / "logs" / "mandate_rejections.jsonl"))
    cfg = build_safe_config()
    guard, provenance = build_guarded_adapter(selftest=args.selftest)

    ctx = {
        "adapter": guard,
        "provenance": provenance,
        "writer": writer,
        "cfg": cfg,
        "options": {
            "per_class": args.per_class,
            "full_universe": args.full_universe,
            "engine_soak_seconds": args.engine_soak_seconds,
        },
    }
    writer.append_log("commissioning.log",
                      f"run started provenance={provenance} evidence={redact_path(str(evidence_dir))}")

    stages = [
        s00_preflight, s01_connectivity, s02_account_identity,
        s03_symbol_catalogue, s04_contract_specs, s05_ticks,
        s06_historical_bars, s07_universe_scanner, s08_shadow_pipeline,
        s08b_shadow_engine_soak,
    ]
    exit_code = 0
    for mod in stages:
        result = mod.run(ctx)
        writer.write_stage(result)
        writer.append_log("commissioning.log",
                          f"{result.stage} status={result.status} errors={len(result.errors)}")
        print(f"[{result.status:8s}] {result.stage}: {result.title}")
        for e in result.errors:
            print(f"           ERROR: {e}")
        if result.status == "FAIL":
            exit_code = 2
            if args.stop_on_fail:
                print("stopping on first failure (--stop-on-fail)")
                break

    # the guard tripwire must be empty -- any blocked attempt is a hard failure
    trip = guard.tripwire
    if trip:
        print(f"[FAIL    ] READ-ONLY GUARD TRIPWIRE: {len(trip)} blocked attempt(s)")
        exit_code = 3
    writer.append_log("commissioning.log", f"tripwire_events={len(trip)} read_calls={guard.read_calls}")

    report = s09_report.run(ctx)
    writer.write_stage(report)
    writer.write_manifest(
        {
            "provenance": str(provenance),
            "read_only_guard": {
                "tripwire_events": trip,
                "read_calls": guard.read_calls,
            },
            "selftest": bool(args.selftest),
            "engine_soak_seconds": int(args.engine_soak_seconds),
        }
    )
    print(f"\nReport: {redact_path(str(evidence_dir / 'commissioning_report.md'))}")
    print(f"Manifest: {redact_path(str(evidence_dir / 'manifest.json'))}")
    if provenance != Provenance.AUTHENTIC_MT5:
        print("\n*** OFFLINE RUN: FIXTURE data only. This is NEVER authentic "
              "broker evidence. ***")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
