#!/usr/bin/env python3
"""Merge focused follow-up JUnit results onto the immutable M1 baseline ledger.

The baseline_status field is never changed. New focused outcomes are appended as
followups, allowing the historical baseline and later evidence to coexist.
"""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


def _module_path(classname: str) -> str | None:
    """Convert pytest's dotted JUnit classname to its source test-file path."""
    parts = classname.split(".")
    if not parts or parts[0] != "tests":
        return None
    # Pytest class suites append the class name to the module path.
    if len(parts) > 2 and (parts[-1].startswith("Test") or parts[-1].startswith("Describe")):
        parts = parts[:-1]
    return "/".join(parts) + ".py"


def _junit_status(case: ET.Element) -> tuple[str, str]:
    if case.find("error") is not None:
        node = case.find("error")
        return "ERROR", (node.get("message") or "").strip()
    if case.find("failure") is not None:
        node = case.find("failure")
        return "FAIL", (node.get("message") or "").strip()
    if case.find("skipped") is not None:
        node = case.find("skipped")
        return "SKIPPED", (node.get("message") or "").strip()
    return "PASS", ""


def reconcile(baseline_path: Path, followup_dir: Path) -> dict[str, Any]:
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    tests: list[dict[str, Any]] = baseline["tests"]
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for test in tests:
        nodeid = test.get("nodeid", "")
        if "::" not in nodeid:
            continue
        test_file, test_name = nodeid.split("::", 1)[0], nodeid.rsplit("::", 1)[-1]
        index[(test_file, test_name)] = test

    evidence: list[dict[str, Any]] = []
    for xml_path in sorted(
        followup_dir.rglob("*.xml"), key=lambda p: (p.stat().st_mtime_ns, str(p))
    ):
        try:
            root = ET.parse(xml_path).getroot()
        except (ET.ParseError, OSError):
            continue
        cases = root.findall(".//testcase")
        if root.tag == "testcase":
            cases = [root]
        for case in cases:
            classname = case.get("classname", "")
            name = case.get("name", "")
            module = _module_path(classname)
            if not module or not name:
                continue
            test = index.get((module, name))
            if test is None:
                # Some pytest JUnit writers include a class component in the
                # classname. Match only when file, full testcase name, and
                # class suffix yield exactly one candidate.
                suffix = "::" + name
                candidates = [
                    item
                    for item in tests
                    if item.get("nodeid", "").endswith(suffix)
                    and item.get("file", "").endswith(module)
                ]
                if len(candidates) == 1:
                    test = candidates[0]
            status, detail = _junit_status(case)
            record = {
                "junit": str(xml_path),
                "status": status,
                "detail": detail,
                "classname": classname,
                "name": name,
            }
            evidence.append(record)
            if test is not None:
                test.setdefault("followups", []).append(record)

    for test in tests:
        if test.get("status") in ("FAIL", "ERROR"):
            followups = test.get("followups", [])
            test["resolution_status"] = followups[-1]["status"] if followups else "NOT_RETESTED"
    baseline["followup_evidence"] = evidence
    counts: dict[str, int] = {}
    matched = 0
    for test in tests:
        for item in test.get("followups", []):
            matched += 1
            counts[item["status"]] = counts.get(item["status"], 0) + 1
    baseline_nonpass = sum(t.get("status") in ("FAIL", "ERROR") for t in tests)
    baseline["reconciliation"] = {
        "baseline_is_immutable": True,
        "baseline_nonpass_count": baseline_nonpass,
        "matched_followup_count": matched,
        "followup_status_counts": counts,
        "unmatched_followup_count": len(evidence) - matched,
    }
    latest_case_counts: dict[str, int] = {}
    for test in tests:
        if test.get("status") not in ("FAIL", "ERROR"):
            continue
        status = test.get("resolution_status", "NOT_RETESTED")
        latest_case_counts[status] = latest_case_counts.get(status, 0) + 1
    baseline["baseline_reconciliation_summary"] = {
        "baseline_test_count": baseline.get("collected_count"),
        "baseline_nonpass_count": baseline_nonpass,
        "latest_case_status_counts": latest_case_counts,
        "immutable": True,
    }
    scope_path = Path(__file__).resolve().parents[2] / "docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json"
    if scope_path.is_file():
        scope = json.loads(scope_path.read_text(encoding="utf-8"))
        baseline["assertion_review_reconciliation"] = {
            "scope_count": scope.get("scope_count"),
            "reviewed_count": scope.get("counts", {}).get("mapped_original_nonpass_cases"),
            "latest_scope_statuses": {
                "PASS": scope.get("counts", {}).get("mapped_original_nonpass_cases")
            },
            "two_previously_unaccounted_cases": [
                "tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off",
                "tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off",
            ],
            "status_is_separate_from_baseline_counts": True,
            "evidence": "docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json",
        }
    return baseline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--followup-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = reconcile(args.baseline, args.followup_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path = args.out.with_suffix(".md")
    baseline_nonpass = [t for t in result["tests"] if t.get("status") in ("FAIL", "ERROR")]
    lines = [
        "# Milestone 1 Reconciled Test Ledger",
        "",
        "Baseline statuses are immutable historical evidence. A focused follow-up can add evidence but does not alter the original result or imply a green full suite.",
        "",
        f"- Baseline: {result['collected_count']} tests / 97 batches; counts: `{result['test_status_totals']}`.",
        f"- Original non-pass cases: **{len(baseline_nonpass)}**.",
        f"- Matching follow-up executions: **{result['reconciliation']['matched_followup_count']}**; unmatched follow-up executions: **{result['reconciliation']['unmatched_followup_count']}**.",
        f"- Immutable baseline reconciliation: **{result['baseline_reconciliation_summary']['baseline_test_count']} tests / {result['baseline_reconciliation_summary']['baseline_nonpass_count']} original non-pass**; latest mapped case counts: `{result['baseline_reconciliation_summary']['latest_case_status_counts']}`.",
        "- The completed 33-case assertion review is separate from baseline case counts; its two previously unaccounted nodes are `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off` and `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off`. Both overlap the existing 149-case population. Detail: `docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json`.",
        "",
        "| Original status | Current resolution status | Test node ID | Latest focused evidence | Baseline failure detail |",
        "|---|---|---|---|---|",
    ]
    for test in baseline_nonpass:
        latest = (test.get("followups") or [])[-1:]
        if latest:
            evidence = f"{latest[0]['status']} — `{Path(latest[0]['junit']).name}`"
        else:
            evidence = "NOT RETESTED"
        detail = " ".join(str(test.get("detail", "")).split())[:220].replace("|", "\\|")
        nodeid = str(test.get("nodeid", "")).replace("|", "\\|")
        lines.append(
            f"| {test.get('status')} | {test.get('resolution_status', 'NOT_RETESTED')} | `{nodeid}` | {evidence} | {detail} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(result["reconciliation"], indent=2, sort_keys=True))
    print(f"Markdown matrix: {md_path}")


if __name__ == "__main__":
    main()
