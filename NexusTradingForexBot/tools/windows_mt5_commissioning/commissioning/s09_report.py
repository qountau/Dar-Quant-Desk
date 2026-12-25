"""s09 -- structured commissioning report generator (readable + JSON summary).

Reads every stage JSON in the evidence directory and produces:
* commissioning_report.md  -- the readable report for the owner
* commissioning_summary.json -- machine summary
The report ALWAYS states which tests were authentic MT5 tests and which were
offline (FIXTURE) tests, per the owner order.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from commissioning.common import StageResult

_ORDER = [
    "s00_preflight", "s01_connectivity", "s02_account_identity",
    "s03_symbol_catalogue", "s04_contract_specs", "s05_ticks",
    "s06_historical_bars", "s07_universe_scanner", "s08_shadow_pipeline",
    "s08b_shadow_engine_soak",
]


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s09_report",
        title="Commissioning report generation",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    writer = ctx["writer"]
    root = writer.root
    stages: dict[str, dict[str, Any]] = {}
    for name in _ORDER:
        p = root / f"{name}.json"
        if p.exists():
            stages[name] = json.loads(p.read_text(encoding="utf-8"))

    authentic = [n for n, s in stages.items() if s.get("provenance") == "AUTHENTIC_MT5"]
    offline = [n for n, s in stages.items() if s.get("provenance") != "AUTHENTIC_MT5"]

    lines: list[str] = []
    lines.append("# NexusTradingForexBot -- Windows MT5 Commissioning Report")
    lines.append("")
    lines.append(f"Generated (UTC): {datetime.now(UTC).isoformat()}")
    lines.append("")
    lines.append("## PROVENANCE STATEMENT (read first)")
    lines.append("")
    if authentic:
        lines.append(
            f"- **AUTHENTIC_MT5 stages (real broker data from YOUR logged-in "
            f"terminal): {', '.join(authentic)}**"
        )
    if offline:
        lines.append(
            f"- **OFFLINE stages ({', '.join(offline)}) -- these used "
            f"FIXTURE/mock data and are NEVER broker evidence**"
        )
    if not authentic:
        lines.append(
            "- **NO AUTHENTIC MT5 DATA IS INCLUDED IN THIS RUN. This is an "
            "OFFLINE SELFTEST and proves nothing about the broker.**"
        )
    lines.append("")
    lines.append("## STAGE RESULTS")
    lines.append("")
    lines.append("| Stage | Status | Provenance | Errors | Warnings |")
    lines.append("|---|---|---|---|---|")
    overall_pass = True
    for name in _ORDER:
        s = stages.get(name)
        if not s:
            lines.append(f"| {name} | NOT_RUN | - | - | - |")
            overall_pass = False
            continue
        status = s.get("status", "?")
        if status == "FAIL":
            overall_pass = False
        lines.append(
            f"| {name} | {status} | {s.get('provenance')} | "
            f"{len(s.get('errors', []))} | {len(s.get('warnings', []))} |"
        )
    lines.append("")
    for name in _ORDER:
        s = stages.get(name)
        if not s:
            continue
        lines.append(f"## {name} -- {s.get('title', '')}")
        lines.append("")
        lines.append(f"- Status: **{s.get('status')}**  · Provenance: `{s.get('provenance')}`")
        for e in s.get("errors", []):
            lines.append(f"- ERROR: {e}")
        for w in s.get("warnings", []):
            lines.append(f"- warning: {w}")
        details = s.get("details", {})
        if details:
            lines.append("")
            lines.append("```json")
            lines.append(json.dumps(details, indent=2, default=str)[:8000])
            lines.append("```")
        lines.append("")

    lines.append("## SAFETY GUARANTEES IN FORCE")
    lines.append("")
    lines.append("- All broker access went through the ReadOnlyBrokerGuard (whitelist-only).")
    lines.append("- No order, position, SL/TP, account-configuration or arming operation is possible in these stages.")
    lines.append("- Account identifiers are redacted; the production 64-hex fingerprint is exported instead of the raw login/server.")
    lines.append("- Execution mode forced to SHADOW in memory; live arming disabled; no digest installed.")
    lines.append("")

    report_path = root / "commissioning_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    summary = {
        "generated_utc": datetime.now(UTC).isoformat(),
        "authentic_stages": authentic,
        "offline_stages": offline,
        "overall_pass": overall_pass,
        "per_stage_status": {n: stages.get(n, {}).get("status", "NOT_RUN") for n in _ORDER},
    }
    (root / "commissioning_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    res.details = summary
    res.status = "PASS" if overall_pass else "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
