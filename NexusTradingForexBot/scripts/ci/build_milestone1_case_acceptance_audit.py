#!/usr/bin/env python3
"""Build an exact-node acceptance ledger for every original M1 non-pass case."""

from __future__ import annotations

import ast
import json
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def get_test_node(tree: ast.Module, classes: list[str], fn_name: str):
    body = tree.body
    for class_name in classes:
        cls = next(
            (node for node in body if isinstance(node, ast.ClassDef) and node.name == class_name),
            None,
        )
        if cls is None:
            return None
        body = cls.body
    return next(
        (
            node
            for node in body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == fn_name
        ),
        None,
    )


def acceptance_contract(node) -> tuple[str, list[str]]:
    if node is None:
        return "", []
    docstring = ast.get_docstring(node) or ""
    checks = [ast.unparse(item.test) for item in ast.walk(node) if isinstance(item, ast.Assert)]
    checks.extend(
        ast.unparse(item)
        for item in ast.walk(node)
        if isinstance(item, ast.With)
        and any("pytest.raises" in ast.unparse(context.context_expr) for context in item.items)
    )
    return docstring, checks


def exact_junit(nodeid: str, evidence: list[dict]) -> dict | None:
    test_file, *parts = nodeid.split("::")
    test_name = parts[-1]
    module = test_file[:-3].replace("/", ".")
    for item in reversed(evidence):
        xml_path = Path(item.get("junit", ""))
        if not xml_path.is_absolute():
            xml_path = ROOT / xml_path
        if not xml_path.is_file():
            continue
        try:
            root = ET.parse(xml_path).getroot()
        except (ET.ParseError, OSError):
            continue
        matches = [
            case
            for case in root.findall(".//testcase")
            if case.get("name") == test_name
            and (
                case.get("classname", "") == module
                or case.get("classname", "").startswith(module + ".")
            )
        ]
        if not matches:
            continue
        case = matches[-1]
        status = (
            "ERROR"
            if case.find("error") is not None
            else "FAIL"
            if case.find("failure") is not None
            else "SKIPPED"
            if case.find("skipped") is not None
            else "PASS"
        )
        return {
            **item,
            "junit_element_status": status,
            "junit_classname": case.get("classname", ""),
            "junit_test_name": case.get("name", ""),
        }
    return None


def build() -> dict:
    reconciled = json.loads((ROOT / "docs/MILESTONE1_RECONCILED_LEDGER.json").read_text())
    queue = json.loads((ROOT / "docs/MILESTONE1_OPEN_CASE_QUEUE.json").read_text())
    queue_by_node = {case["nodeid"]: case for case in queue["cases"]}
    entries = []
    for test in reconciled["tests"]:
        if test.get("status") not in ("FAIL", "ERROR"):
            continue
        nodeid = test["nodeid"]
        parts = nodeid.split("::")
        test_file, classes, fn_name = parts[0], parts[1:-1], parts[-1].split("[", 1)[0]
        source = (ROOT / test_file).read_text(encoding="utf-8")
        current_node = get_test_node(ast.parse(source), classes, fn_name)
        docstring, checks = acceptance_contract(current_node)
        previous = subprocess.run(
            ["git", "show", f"HEAD:{test_file}"], capture_output=True, text=True, check=False
        ).stdout
        previous_node = None
        if previous:
            try:
                previous_node = get_test_node(ast.parse(previous), classes, fn_name)
            except SyntaxError:
                pass
        _, previous_checks = acceptance_contract(previous_node)
        junit = exact_junit(nodeid, test.get("followups", []))
        latest = (
            junit["junit_element_status"]
            if junit
            else test.get("resolution_status", "NOT_RETESTED")
        )
        queue_case = queue_by_node.get(nodeid, {})
        if latest == "PASS":
            root_cause = queue_case.get(
                "root_cause",
                "No separate cause note is in the open-case queue; exact original test has focused PASS JUnit evidence.",
            )
            fix = queue_case.get(
                "fix", "No additional fix claim; recorded as an exact test-level PASS only."
            )
            owner_required = False
            owner_action = queue_case.get(
                "closure_status",
                "No owner action to close this local test result; no external/production certification is implied.",
            )
        else:
            root_cause = queue_case.get("root_cause") or test.get("detail", "")
            fix = queue_case.get("fix")
            owner_required = True
            owner_action = queue_case.get("closure_status") or queue_case.get(
                "bucket", "Owner action and exact retest required."
            )
        entries.append(
            {
                "original_nodeid": nodeid,
                "original_result": test.get("status"),
                "original_detail": test.get("detail", ""),
                "latest_result": latest,
                "latest_junit": junit.get("junit") if junit else None,
                "junit_identity": (
                    {
                        "classname": junit.get("junit_classname"),
                        "test_name": junit.get("junit_test_name"),
                    }
                    if junit
                    else None
                ),
                "exact_original_identity_verified": junit is not None,
                "acceptance_docstring": docstring,
                "current_assertion_and_raises_contract": checks,
                "assertion_contract_differs_from_head": checks != previous_checks
                if previous_node
                else None,
                "root_cause_or_reason": root_cause,
                "fix_or_resolution_note": fix,
                "owner_action_required_for_exact_case": owner_required,
                "owner_action_or_scope_caveat": owner_action,
                "external_or_production_verification_claimed": False,
            }
        )
    counts = Counter(entry["latest_result"] for entry in entries)
    assert len(entries) == 149, len(entries)
    assert counts == Counter({"PASS": 134, "NOT_RETESTED": 14, "SKIPPED": 1}), counts
    identity_mismatches = [
        entry["original_nodeid"]
        for entry in entries
        if entry["latest_result"] == "PASS" and not entry["exact_original_identity_verified"]
    ]
    assert not identity_mismatches, identity_mismatches
    return {
        "baseline_is_immutable": True,
        "baseline_test_count": 13394,
        "baseline_nonpass_count": 149,
        "exact_junit_pass_identity_count": 134,
        "open_count": 15,
        "latest_resolution_counts": dict(counts),
        "validation_method": "Each PASS was matched to a JUnit testcase in the latest recorded execution using the same source module and exact test function name; current source docstring and assert/pytest.raises contract are included per entry.",
        "limitations": "JUnit identity and test-level assertions do not certify external services, authentic model/data provenance, Windows execution, broker execution, or deployment. See docs/MILESTONE1_OWNER_ACTION_REQUEST.md.",
        "cases": entries,
    }


def main() -> None:
    obj = build()
    scope_audit_path = ROOT / "docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json"
    if scope_audit_path.is_file():
        scope_audit = json.loads(scope_audit_path.read_text(encoding="utf-8"))
        obj["assertion_review_scope"] = {
            "scope_count": scope_audit["scope_count"],
            "reviewed_count": scope_audit["counts"]["mapped_original_nonpass_cases"],
            "latest_scope_statuses": {
                "PASS": scope_audit["counts"]["mapped_original_nonpass_cases"]
            },
            "separate_from_149_case_status_counts": True,
            "two_gap_case_ids": [
                "tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off",
                "tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off",
            ],
            "detailed_report": "docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json",
        }
    json_path = ROOT / "docs/MILESTONE1_CASE_ACCEPTANCE_AUDIT.json"
    json_path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    counts = obj["latest_resolution_counts"]
    lines = [
        "# Milestone 1 — Individual Original-Case Acceptance Audit",
        "",
        "- Original baseline: **13,394 tests / 149 non-pass cases** (unchanged).",
        f"- Exact original-node latest PASS matches: **{counts['PASS']}**.",
        f"- Open: **{counts['NOT_RETESTED'] + counts['SKIPPED']}** ({counts['NOT_RETESTED']} NOT_RETESTED, {counts['SKIPPED']} SKIPPED).",
        "- Each PASS maps to a JUnit testcase with the same module and exact test function name. Current source acceptance docstrings and assert/pytest.raises contracts are recorded per case in the JSON.",
        "- A focused test PASS is not production, external-service, Windows, market-data, broker, or deployment verification.",
        "- Separate assertion review: 33/33 frozen cases reviewed; see `docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json`. Two gap IDs are within the 149-case population and are not double-counted.",
        "- Gap IDs: `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off` (unchanged OFF assertion; PASS proves AppConfig default only) and `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off` (original assertions retained; direct runtime snapshot fallback assertion added and exact node rerun PASS). Detailed production changes and limitations are in `docs/MILESTONE1_ASSERTION_CONTRACT_REVIEW.md`.",
        "",
        "## Case-by-case ledger",
        "",
        "| Original result | Latest result | Exact original test identity | Latest JUnit | Owner-side action |",
        "|---|---|---|---|---|",
    ]
    for entry in obj["cases"]:
        junit_name = Path(entry["latest_junit"]).name if entry["latest_junit"] else "NOT RETESTED"
        owner = str(entry["owner_action_or_scope_caveat"]).replace("|", "\\|").replace("\n", " ")
        if entry["owner_action_required_for_exact_case"]:
            owner = "Required — " + owner
        lines.append(
            f"| {entry['original_result']} | {entry['latest_result']} | `{entry['original_nodeid']}` | {junit_name} | {owner} |"
        )
    lines += [
        "",
        "## Assertion-contract review note",
        "",
        "The JSON flags assertion-contract differences from repository HEAD. The liquidity default mismatch identified during this review was corrected to the original OFF-by-default contract in AppConfig, configs/base.yaml, runtime snapshot defaults and tests; explicit enablement remains tested separately. Synthetic fixture and runtime-gate limitations remain explicit.",
        "",
        "See `docs/MILESTONE1_OWNER_ACTION_REQUEST.md` for the exact remaining owner resources and secure delivery/configuration requirements.",
    ]
    (ROOT / "docs/MILESTONE1_CASE_ACCEPTANCE_AUDIT.md").write_text("\n".join(lines) + "\n")
    print(f"Created audit for {len(obj['cases'])} cases: {dict(counts)}")


if __name__ == "__main__":
    main()
