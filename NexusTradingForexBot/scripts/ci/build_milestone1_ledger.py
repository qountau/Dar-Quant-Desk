#!/usr/bin/env python3
"""Build a traceable Milestone 1 test ledger from collector, batch records and JUnit.

The ledger is evidence-only: missing results remain NOT_RUN/BLOCKED, never pass.
"""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path


def local_counts(root: Path) -> dict[str, int]:
    return {
        str(k): int(v or 0)
        for k, v in root.attrib.items()
        if k in {"tests", "failures", "errors", "skipped"}
    }


def case_outcome(case: ET.Element) -> tuple[str, str]:
    failure = case.find("failure")
    error = case.find("error")
    skipped = case.find("skipped")
    if failure is not None:
        return "FAIL", " ".join((failure.get("message", ""), "".join(failure.itertext()))).strip()
    if error is not None:
        return "ERROR", " ".join((error.get("message", ""), "".join(error.itertext()))).strip()
    if skipped is not None:
        return "SKIPPED", " ".join(
            (skipped.get("message", ""), "".join(skipped.itertext()))
        ).strip()
    return "PASS", ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--collected", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    repo, run_dir = args.repo.resolve(), args.run_dir.resolve()
    manifest = json.loads((run_dir / "manifest.json").read_text())
    collected = json.loads(args.collected.read_text())
    by_file: dict[str, list[str]] = defaultdict(list)
    for item in collected.get("items", []):
        by_file[Path(item["path"]).relative_to(repo).as_posix()].append(item["nodeid"])

    file_to_batch: dict[str, tuple[str, str]] = {}
    for cat, batches in manifest.get("category_batches", {}).items():
        for index, files in enumerate(batches, 1):
            batch_id = f"{cat}-{index:03d}"
            for filename in files:
                file_to_batch[filename] = (cat, batch_id)

    # Test-level ledger starts pessimistically. A case is changed only by JUnit evidence.
    test_rows: dict[str, dict] = {}
    for filename, nodeids in by_file.items():
        cat, batch = file_to_batch.get(filename, ("UNCATEGORIZED", "UNSCHEDULED"))
        for nodeid in nodeids:
            test_rows[nodeid] = {
                "nodeid": nodeid,
                "file": filename,
                "category": cat,
                "batch": batch,
                "status": "NOT_RUN",
                "duration_seconds": None,
                "detail": "No matching JUnit testcase in current run.",
                "junit": None,
            }

    batch_rows = []
    for cat, batches in manifest.get("category_batches", {}).items():
        for index, files in enumerate(batches, 1):
            batch_id = f"{cat}-{index:03d}"
            prefix = run_dir / cat / batch_id
            done_path, xml_path, log_path = (
                prefix.with_suffix(".done.json"),
                prefix.with_suffix(".xml"),
                prefix.with_suffix(".log"),
            )
            record = json.loads(done_path.read_text()) if done_path.exists() else None
            state = "COMPLETED" if record else ("RUNNING" if log_path.exists() else "NOT_STARTED")
            duration = record.get("elapsed_seconds") if record else None
            batch_row = {
                "category": cat,
                "batch": batch_id,
                "state": state,
                "files": files,
                "duration_seconds": duration,
                "counts": record.get("counts", {}) if record else {},
                "returncode": record.get("returncode") if record else None,
                "log": str(log_path),
                "junit": str(xml_path) if xml_path.exists() else None,
                "failure_details": [],
            }
            if xml_path.exists():
                try:
                    xroot = ET.parse(xml_path).getroot()
                    cases = xroot.findall(".//testcase")
                    for case in cases:
                        classname = case.get("classname", "")
                        # pytest may write either the module or ``module.TestClass``
                        # into classname. Resolve against the collected inventory.
                        module_file = classname.replace(".", "/") + ".py"
                        candidates = by_file.get(module_file, [])
                        class_component = None
                        if not candidates and "." in classname:
                            module_file = classname.rsplit(".", 1)[0].replace(".", "/") + ".py"
                            candidates = by_file.get(module_file, [])
                            class_component = classname.rsplit(".", 1)[-1]
                        name = case.get("name", "")
                        if class_component:
                            selected = [
                                nid
                                for nid in candidates
                                if nid.partition("::")[2] == f"{class_component}::{name}"
                            ]
                        else:
                            selected = [nid for nid in candidates if nid.partition("::")[2] == name]
                        if not selected:
                            # JUnit may encode parameter details differently from pytest node IDs.
                            suffix = f"{class_component}::{name}" if class_component else name
                            selected = [
                                nid for nid in candidates if nid.partition("::")[2].endswith(suffix)
                            ]
                        status, detail = case_outcome(case)
                        if len(selected) == 1:
                            row = test_rows[selected[0]]
                            row.update(
                                status=status,
                                duration_seconds=float(case.get("time", "0") or 0),
                                detail=detail,
                                junit=str(xml_path),
                            )
                        elif status != "PASS":
                            batch_row["failure_details"].append(
                                {
                                    "classname": classname,
                                    "name": name,
                                    "status": status,
                                    "detail": detail,
                                    "mapping": "unmatched or ambiguous node ID",
                                }
                            )
                except (ET.ParseError, OSError) as exc:
                    batch_row["failure_details"].append(
                        {"status": "JUNIT_INVALID", "detail": str(exc)}
                    )
            if (
                record
                and record.get("returncode") not in (0, None)
                and not batch_row["failure_details"]
            ):
                batch_row["failure_details"].append(
                    {
                        "status": "FAIL_OR_BLOCKED",
                        "detail": "Nonzero pytest return; inspect batch log and JUnit.",
                    }
                )
            batch_rows.append(batch_row)

    for row in test_rows.values():
        if row["status"] == "NOT_RUN":
            cat, batch = row["category"], row["batch"]
            p = run_dir / cat / batch
            if p.with_suffix(".done.json").exists() and p.with_suffix(".xml").exists():
                row["status"] = "BLOCKED_OR_UNMAPPED"
                row["detail"] = (
                    "Batch completed but testcase did not map unambiguously to a collected node ID; reconcile manually."
                )
            elif p.with_suffix(".log").exists():
                row["status"] = "BLOCKED" if not p.with_suffix(".done.json").exists() else "NOT_RUN"
                row["detail"] = "Batch started but no matching testcase result was recorded."

    totals = Counter(row["status"] for row in test_rows.values())
    batch_totals = Counter(row["state"] for row in batch_rows)
    payload = {
        "source_state": manifest.get("source_state"),
        "collected_count": len(test_rows),
        "collection_errors": collected.get("collection_errors", []),
        "test_status_totals": dict(totals),
        "batch_state_totals": dict(batch_totals),
        "tests": sorted(test_rows.values(), key=lambda r: r["nodeid"]),
        "batches": batch_rows,
        "run_manifest": str(run_dir / "manifest.json"),
        "collector_manifest": str(args.collected.resolve()),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    json_path = args.out.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    lines = [
        "# Dar Quant Desk — Milestone 1 Test Ledger",
        "",
        "> Live evidence ledger generated from the frozen collector manifest, per-batch `.done.json`, JUnit XML and logs. Missing evidence is never a pass.",
        "",
        f"- Collected node IDs: **{len(test_rows)}**",
        f"- Per-test status totals: `{dict(totals)}`",
        f"- Batch state totals: `{dict(batch_totals)}`",
        f"- Run manifest: `{run_dir / 'manifest.json'}`",
        f"- Collected IDs: `{args.collected.resolve()}`",
        f"- Machine-readable ledger: `{json_path}`",
        "",
        "## Batch evidence",
        "",
        "| Category | Batch | State | Tests / pass / fail / error / skip | Duration (s) | Files | Log | JUnit |",
        "|---|---|---|---:|---:|---|---|---|",
    ]
    for b in batch_rows:
        c = b["counts"]
        tests = (
            f"{c.get('tests', 0)} / {c.get('passed', 0)} / {c.get('failures', 0)} / {c.get('errors', 0)} / {c.get('skipped', 0)}"
            if c
            else "—"
        )
        dur = f"{b['duration_seconds']:.2f}" if b["duration_seconds"] is not None else "—"
        files = "<br>".join(b["files"])
        lines.append(
            f"| {b['category']} | {b['batch']} | {b['state']} | {tests} | {dur} | {files} | `{b['log']}` | `{b['junit'] or 'not yet present'}` |"
        )
    lines += ["", "## Failure / blocker details", ""]
    findings = [(b, d) for b in batch_rows for d in b["failure_details"]]
    for b, d in findings:
        lines.append(
            f"- **{b['batch']} / {d.get('status', 'DETAIL')}** ({d.get('classname', '')}::{d.get('name', '')}): {d.get('detail', '')[:1200]}"
        )
    failed_tests = [row for row in test_rows.values() if row["status"] in {"FAIL", "ERROR"}]
    if failed_tests:
        lines += [
            "",
            f"### Per-test failures and errors, raw JUnit detail ({len(failed_tests)})",
            "",
        ]
        for row in sorted(failed_tests, key=lambda rec: rec["nodeid"]):
            lines.append(
                f"- **{row['batch']}** `{row['nodeid']}` — {row['detail'][:1200]} (log: `{row['junit'] or 'see batch log'}`)"
            )
    else:
        lines.append("No failed JUnit testcases in the current ledger snapshot.")
    lines += [
        "",
        "## Per-test traceability",
        "",
        "Each collected node ID and its current evidence status is recorded in the JSON ledger under `tests`; the batch table above provides file list, duration, outcome counts, log, and JUnit references. Test failures are raw JUnit evidence, not automatically reclassified as environment blockers. Re-run this generator after root-cause reviews.",
        "",
    ]
    args.out.write_text("\n".join(lines))
    print(
        json.dumps(
            {
                "markdown": str(args.out),
                "json": str(json_path),
                "test_status_totals": dict(totals),
                "batch_state_totals": dict(batch_totals),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
