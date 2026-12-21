#!/usr/bin/env python3
"""Recheck the original 33-case assertion review using broader AST evidence.

This is a review aid, not a proof of semantic equivalence. It compares exact
function bodies/decorators/fixtures to repository HEAD and extracts assertion,
exception, and control-flow surfaces so that a reviewer can spot changes the
former assert-list detector could miss.
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXTRA_SCOPE = {
    "tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off",
    "tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off",
}


def locate(tree: ast.Module, classes: list[str], fn_name: str):
    body = tree.body
    for class_name in classes:
        cls = next((n for n in body if isinstance(n, ast.ClassDef) and n.name == class_name), None)
        if cls is None:
            return None
        body = cls.body
    return next(
        (
            n
            for n in body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fn_name
        ),
        None,
    )


def raises_contract(node: ast.AST) -> list[str]:
    out: list[str] = []
    for n in ast.walk(node):
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "raises"
        ):
            out.append(ast.unparse(n))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "raises":
            out.append(ast.unparse(n))
    return sorted(out)


def assertion_contract(node: ast.AST) -> list[str]:
    out: list[str] = []
    for n in ast.walk(node):
        if isinstance(n, ast.Assert):
            out.append(
                "assert " + ast.unparse(n.test) + (f", {ast.unparse(n.msg)}" if n.msg else "")
            )
        elif isinstance(n, ast.Call):
            fn = ast.unparse(n.func)
            if fn.startswith("self.assert") or fn.startswith("pytest."):
                out.append(ast.unparse(n))
    return sorted(out)


def ast_digest(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    blob = ast.dump(node, annotate_fields=True, include_attributes=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def control_flow(node: ast.AST | None) -> dict[str, int]:
    names = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.Match, ast.Assert)
    return (
        {kind.__name__: sum(isinstance(n, kind) for n in ast.walk(node)) for kind in names}
        if node
        else {}
    )


def current_scope() -> list[str]:
    audit = json.loads((ROOT / "docs/MILESTONE1_CASE_ACCEPTANCE_AUDIT.json").read_text())
    changed = {
        item["original_nodeid"]
        for item in audit["cases"]
        if item.get("assertion_contract_differs_from_head") is True
    }
    # The original 31-node review list predates the new runtime fallback
    # assertion added to task02_02 in this continuation. Exclude that new
    # tightening assertion when reconstructing the frozen original scope.
    new_tightening = (
        "tests/unit/test_liquidity_task02_integration.py::"
        "test_task02_02_missing_setting_resolves_off"
    )
    original_detected = changed - {new_tightening}
    scope = sorted(original_detected | EXTRA_SCOPE)
    if len(original_detected) != 31 or len(scope) != 33:
        raise RuntimeError(
            f"Expected frozen scope 31+2=33; got {len(original_detected)}+extra={len(scope)}"
        )
    return scope


def main() -> None:
    audit = json.loads((ROOT / "docs/MILESTONE1_CASE_ACCEPTANCE_AUDIT.json").read_text())
    status_by_node = {x["original_nodeid"]: x for x in audit["cases"]}
    rows = []
    for nodeid in current_scope():
        path, *parts = nodeid.split("::")
        test_name = parts[-1].split("[", 1)[0]
        classes = parts[:-1]
        current_source = (ROOT / path).read_text(encoding="utf-8")
        original_source = subprocess.run(
            ["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout
        old_node = locate(ast.parse(original_source), classes, test_name)
        new_node = locate(ast.parse(current_source), classes, test_name)
        if old_node is None or new_node is None:
            raise RuntimeError(f"Could not locate exact function in HEAD/worktree: {nodeid}")
        old_asserts, new_asserts = assertion_contract(old_node), assertion_contract(new_node)
        old_raises, new_raises = raises_contract(old_node), raises_contract(new_node)
        params = [
            a.arg
            for a in (*new_node.args.posonlyargs, *new_node.args.args, *new_node.args.kwonlyargs)
        ]
        original_case = status_by_node.get(nodeid, {})
        rows.append(
            {
                "nodeid": nodeid,
                "mapped_original_nonpass_case": bool(original_case),
                "latest_mapped_status": original_case.get("latest_result"),
                "latest_exact_junit": original_case.get("latest_junit"),
                "original_assertion_contract": old_asserts,
                "current_assertion_contract": new_asserts,
                "assertion_contract_changed": old_asserts != new_asserts,
                "original_raises_contract": old_raises,
                "current_raises_contract": new_raises,
                "raises_contract_changed": old_raises != new_raises,
                "original_function_ast_sha256": ast_digest(old_node),
                "current_function_ast_sha256": ast_digest(new_node),
                "function_ast_changed": ast_digest(old_node) != ast_digest(new_node),
                "original_fixture_parameters": [
                    a.arg
                    for a in (
                        *old_node.args.posonlyargs,
                        *old_node.args.args,
                        *old_node.args.kwonlyargs,
                    )
                ],
                "current_fixture_parameters": params,
                "decorators_current": [ast.unparse(d) for d in new_node.decorator_list],
                "control_flow_counts_original": control_flow(old_node),
                "control_flow_counts_current": control_flow(new_node),
                "review_disposition_source": "docs/MILESTONE1_ASSERTION_CONTRACT_REVIEW.md; see the exact-node row or the two-gap addendum",
            }
        )
    result = {
        "scope_count": len(rows),
        "scope_origin": "The frozen original 31 nodes flagged by the first explicit-assert/pytest.raises comparison plus the two exact liquidity default nodes omitted because their expected assertions had been restored to match HEAD. The current test02_02 assertion includes an additional runtime-fallback proof added after the original scope was frozen; it does not add a 34th review case.",
        "comparison_base": "Git HEAD test function AST versus current worktree; historical baseline JUnit remains immutable and separate.",
        "counts": {
            "assertion_contract_changed": sum(r["assertion_contract_changed"] for r in rows),
            "raises_contract_changed": sum(r["raises_contract_changed"] for r in rows),
            "function_ast_changed": sum(r["function_ast_changed"] for r in rows),
            "mapped_original_nonpass_cases": sum(r["mapped_original_nonpass_case"] for r in rows),
        },
        "limitations": [
            "AST identity/digests detect syntax-structure changes, not semantic equivalence, reachability, runtime coverage, or whether a passing branch executes the original behavior.",
            "This extractor records pytest.raises calls, assert statements, unittest-style self.assert* calls, decorators, direct fixture parameters, and basic control-flow counts. It may miss custom assertion helpers, fixtures defined outside the function, indirect imports, monkeypatch side effects, dynamically generated tests, and behavior hidden in external services.",
            "A function AST can remain unchanged while a referenced fixture, helper, production implementation, environment, or test collection changes. Those must be reviewed separately; AST matching cannot establish authentic data/model provenance or external platform execution.",
            "The 33-case scope review is not a substitute for acceptance review of all 13,394 tests. Exact JUnit identity confirms the node executed, not the adequacy of its oracle.",
        ],
        "cases": rows,
    }
    out = ROOT / "docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result["counts"], indent=2, sort_keys=True))
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
