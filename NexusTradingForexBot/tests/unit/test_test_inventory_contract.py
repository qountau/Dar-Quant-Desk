from __future__ import annotations

import json
import sys
from pathlib import Path

from scripts.ci.test_inventory import build_inventory


def test_collected_inventory_marks_absent_junit_as_not_run_and_matches_observed(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    test_file = root / "tests" / "unit" / "test_sample_security.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text("def test_seen(): pass\ndef test_missing(): pass\n", encoding="utf-8")
    collected = root / "collected.json"
    collected.write_text(
        json.dumps(
            {
                "pytest_exit_code": 0,
                "collection_errors": [],
                "collected_count": 2,
                "items": [
                    {"nodeid": "tests/unit/test_sample_security.py::test_seen"},
                    {"nodeid": "tests/unit/test_sample_security.py::test_missing"},
                ],
            }
        ),
        encoding="utf-8",
    )
    junit = root / "results.xml"
    junit.write_text(
        '<testsuite tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="tests.unit.test_sample_security" name="test_seen" time="0.03" />'
        "</testsuite>",
        encoding="utf-8",
    )

    rows = build_inventory(root, [junit], collected)

    assert len(rows) == 2
    assert rows[0]["actual_result"] == "passed"
    assert rows[0]["runtime_seconds"] == 0.03
    assert rows[0]["category"] == "security"
    missing = next(row for row in rows if row["test_id"].endswith("test_missing"))
    assert missing["actual_result"] == "not_run"
    assert missing["failure_classification"] == "not_executed_or_no_matching_junit"


def test_junit_case_without_collection_entry_is_not_silently_dropped(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "tests" / "unit").mkdir(parents=True)
    collected = root / "collected.json"
    collected.write_text(json.dumps({"items": [], "collected_count": 0}), encoding="utf-8")
    junit = root / "results.xml"
    junit.write_text(
        '<testsuite tests="1"><testcase classname="tests.unit.test_orphan" name="test_x" /></testsuite>',
        encoding="utf-8",
    )

    rows = build_inventory(root, [junit], collected)

    assert len(rows) == 1
    assert rows[0]["actual_result"] == "unmatched_junit"
    assert rows[0]["failure_classification"] == "not_in_collection_manifest"


def test_category_batch_limits_isolate_nested_cli_and_large_ml_runs() -> None:
    # Import the runner without relying on script-directory import behavior.
    scripts = Path(__file__).resolve().parents[2] / "scripts" / "ci"
    sys.path.insert(0, str(scripts))
    from run_test_groups import build_batch_plan, category_batches

    files = [Path(f"tests/unit/test_x_{i}.py") for i in range(11)]
    assert [len(batch) for batch in category_batches("cli_subprocess", files, 15)] == [1] * 11
    assert max(map(len, category_batches("ml_torch", files, 15))) == 4
    groups = {
        name: []
        for name in (
            "fast_unit",
            "integration",
            "database",
            "ml_torch",
            "cli_subprocess",
            "security",
            "windows_mt5",
            "external_data",
        )
    }
    groups["fast_unit"] = files[:]
    groups["cli_subprocess"] = files[:]
    groups["ml_torch"] = files[:]
    plan = build_batch_plan(groups, 15)
    assert sum(len(batches) for batches in plan.values()) == 1 + 11 + 3
