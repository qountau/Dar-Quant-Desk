#!/usr/bin/env python3
"""Serial, category-aware pytest runner with SSD temp, JUnit, and inventory.

No tests are removed or skipped by this runner. Batches run in one process at a
time and keep all test temp data on the same local SSD as the working snapshot.
An incomplete batch is recorded as incomplete and never counted as passed.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

try:  # script execution and package-imported diagnostics are both supported
    from .test_inventory import CATEGORIES, classify_file, discover_files, write_inventory
except ImportError:
    from test_inventory import CATEGORIES, classify_file, discover_files, write_inventory


def junit_counts(path: Path) -> dict[str, int]:
    if not path.is_file():
        return {k: 0 for k in ("tests", "passed", "failures", "errors", "skipped")}
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    out = {k: 0 for k in ("tests", "failures", "errors", "skipped")}
    for suite in suites:
        for key in out:
            out[key] += int(suite.attrib.get(key, 0))
    out["passed"] = out["tests"] - out["failures"] - out["errors"] - out["skipped"]
    return out


def category_batches(category: str, files: list[Path], default_size: int) -> list[list[Path]]:
    """Keep heavyweight domains and subprocess contracts in small fresh processes."""
    limits = {
        "fast_unit": default_size,
        "integration": min(default_size, 10),
        "database": min(default_size, 15),
        "ml_torch": min(default_size, 4),
        "cli_subprocess": 1,
        "security": min(default_size, 10),
        "windows_mt5": min(default_size, 8),
        "external_data": min(default_size, 5),
    }
    limit = max(1, limits.get(category, default_size))
    if category != "ml_torch":
        return [files[i : i + limit] for i in range(0, len(files), limit)]
    batches: list[list[Path]] = []
    pending: list[Path] = []
    for path in files:
        if path.name == "test_70d_model_validation_task4.py":
            if pending:
                batches.extend(pending[i : i + limit] for i in range(0, len(pending), limit))
                pending = []
            batches.append([path])
        else:
            pending.append(path)
    if pending:
        batches.extend(pending[i : i + limit] for i in range(0, len(pending), limit))
    return batches


def build_batch_plan(
    groups: dict[str, list[Path]], default_size: int
) -> dict[str, list[list[Path]]]:
    """Build the category plan once so execution and completion accounting agree."""
    return {
        category: category_batches(category, groups[category], default_size)
        for category in CATEGORIES
    }


def _process_tree(root_pid: int) -> list[dict[str, Any]]:
    """Snapshot the pytest process and descendants from procfs for hang/crash evidence."""
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return [{"pid": root_pid, "state": "procfs_unavailable"}]
    records: dict[int, dict[str, Any]] = {}
    parents: dict[int, int] = {}
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        try:
            status = (entry / "status").read_text(encoding="ascii", errors="replace")
            parent_line = next(
                (line for line in status.splitlines() if line.startswith("PPid:")), "PPid:\t0"
            )
            ppid = int(parent_line.split()[1])
            state_line = next(
                (line for line in status.splitlines() if line.startswith("State:")), "State:\t?"
            )
            rss_line = next(
                (line for line in status.splitlines() if line.startswith("VmRSS:")), "VmRSS:\t0 kB"
            )
            cmd = (
                (entry / "cmdline")
                .read_bytes()
                .replace(b"\\0", b" ")
                .decode("utf-8", errors="replace")
                .strip()
            )
            parents[pid] = ppid
            records[pid] = {
                "pid": pid,
                "ppid": ppid,
                "state": state_line.split(":", 1)[-1].strip(),
                "rss": rss_line.split(":", 1)[-1].strip(),
                "cmd": cmd[:300],
            }
        except (OSError, ValueError, StopIteration):
            continue
    wanted = {root_pid}
    changed = True
    while changed:
        changed = False
        for pid, ppid in parents.items():
            if ppid in wanted and pid not in wanted:
                wanted.add(pid)
                changed = True
    return [records[pid] for pid in sorted(wanted) if pid in records]


def _resource_snapshot(root: Path, pid: int) -> dict[str, Any]:
    result: dict[str, Any] = {"processes": _process_tree(pid)}
    try:
        usage = shutil.disk_usage(root)
        result["snapshot_disk"] = {"free_bytes": usage.free, "total_bytes": usage.total}
    except OSError as exc:
        result["snapshot_disk_error"] = str(exc)
    for name in (
        "memory.current",
        "memory.max",
        "memory.events",
        "memory/memory.usage_in_bytes",
        "memory/memory.limit_in_bytes",
        "memory/memory.oom_control",
    ):
        path = Path("/sys/fs/cgroup") / name
        try:
            result[name] = path.read_text(encoding="ascii").strip()[:1000]
        except OSError:
            continue
    return result


def git_state(root: Path) -> dict[str, Any]:
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_OPTIONAL_LOCKS": "0",
    }

    def run(*args: str) -> str:
        try:
            return subprocess.check_output(
                ["git", "-C", str(root), *args], env=env, stderr=subprocess.DEVNULL, text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return "unavailable"

    return {
        "root": str(root),
        "branch": run("branch", "--show-current"),
        "head": run("rev-parse", "HEAD"),
        "status_porcelain": run("status", "--short"),
    }


def run() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument(
        "--python", type=Path, default=Path("/home/user/NexusTradingForexBot/.venv/bin/python")
    )
    parser.add_argument("--batch-size", type=int, default=15)
    parser.add_argument("--timeout", type=int, default=1500)
    parser.add_argument(
        "--mypy-typeshed-dir",
        type=Path,
        help="local equivalent typeshed path for nested full-gate checks",
    )
    parser.add_argument("--result-dir", type=Path)
    parser.add_argument(
        "--collected-manifest",
        type=Path,
        help="reuse a fresh pytest collection JSON instead of recollecting",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="rerun even batches with an existing JUnit and done record",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    result_dir = (args.result_dir or root / ".test-groups").resolve()
    result_dir.mkdir(parents=True, exist_ok=True)
    tmp_root = root / ".pytest-tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    try:
        same_device = os.stat(root).st_dev == os.stat(tmp_root).st_dev
    except OSError:
        same_device = False
    if not same_device:
        raise SystemExit(
            "refusing to run: pytest temp directory is not on the working snapshot's local filesystem"
        )
    mypy_typeshed = args.mypy_typeshed_dir.resolve() if args.mypy_typeshed_dir else None
    if mypy_typeshed is not None and not mypy_typeshed.is_dir():
        raise SystemExit(
            f"configured local mypy typeshed directory does not exist: {mypy_typeshed}"
        )
    collected_path = (
        args.collected_manifest.resolve()
        if args.collected_manifest
        else result_dir / "collected.json"
    )
    if args.collected_manifest is None:
        collect_log = result_dir / "collect.log"
        collect_command = [
            str(args.python.resolve()),
            str(root / "scripts/ci/collect_test_ids.py"),
            "--root",
            str(root),
            "--output",
            str(collected_path),
            "tests",
        ]
        with collect_log.open("w", encoding="utf-8", errors="replace") as log:
            collect_proc = subprocess.run(
                collect_command,
                cwd=root,
                env={
                    **os.environ,
                    "TMPDIR": str(tmp_root),
                    "PYTHONFAULTHANDLER": "1",
                    "PYTHONUNBUFFERED": "1",
                },
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if collect_proc.returncode != 0 or not collected_path.is_file():
            raise SystemExit(
                f"pytest collection failed (rc={collect_proc.returncode}); see {collect_log}; refusing to execute a partial plan"
            )
    collected_payload = json.loads(collected_path.read_text(encoding="utf-8"))
    if collected_payload.get("pytest_exit_code") != 0 or collected_payload.get("collection_errors"):
        raise SystemExit(
            "collection manifest records collection errors; refusing to execute incomplete test plan"
        )
    source_candidate_files = discover_files(root)
    collected_relpaths = sorted(
        {item["nodeid"].split("::", 1)[0] for item in collected_payload.get("items", [])}
    )
    files = [root / rel for rel in collected_relpaths]
    missing_collected_paths = [str(p) for p in files if not p.is_file()]
    if missing_collected_paths:
        raise SystemExit(
            f"collection manifest points to missing test source(s): {missing_collected_paths[:10]}"
        )
    groups: dict[str, list[Path]] = {name: [] for name in CATEGORIES}
    for path in files:
        cat, _ = classify_file(
            path.relative_to(root), path.read_text(encoding="utf-8", errors="replace")
        )
        groups[cat].append(path)
    batch_plan = build_batch_plan(groups, args.batch_size)
    manifest = {
        "source_state": git_state(root),
        "default_batch_size_files": args.batch_size,
        "timeout_seconds_per_batch": args.timeout,
        "collected_test_file_count": len(files),
        "source_test_file_candidates": len(source_candidate_files),
        "collected_test_count": collected_payload.get("collected_count"),
        "collection_errors": collected_payload.get("collection_errors", []),
        "category_file_counts": {k: len(v) for k, v in groups.items()},
        "category_batches": {
            k: [[str(p.relative_to(root)) for p in batch] for batch in batch_plan[k]]
            for k in CATEGORIES
        },
        "execution_policy": {
            "serial_batches": True,
            "pytest_workers_for_nested_gate": 1,
            "threads": {
                "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
            },
            "tmpdir": str(tmp_root),
            "mypy_custom_typeshed_dir": str(mypy_typeshed) if mypy_typeshed else None,
            "test_selection_reduced": False,
        },
    }
    (result_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"INVENTORY files={len(files)} groups={manifest['category_file_counts']} root={root}",
        flush=True,
    )
    records: list[dict[str, Any]] = []
    stopped_on_mount = False
    for category in CATEGORIES:
        category_dir = result_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)
        batches = batch_plan[category]
        for index, batch in enumerate(batches, 1):
            stem = f"{category}-{index:03d}"
            xml_path = category_dir / f"{stem}.xml"
            log_path = category_dir / f"{stem}.log"
            done_path = category_dir / f"{stem}.done.json"
            if not args.force and done_path.exists() and xml_path.exists():
                rec = json.loads(done_path.read_text(encoding="utf-8"))
                records.append(rec)
                print(f"RESUME {stem} rc={rec['returncode']} counts={rec['counts']}", flush=True)
                continue
            basetemp = tmp_root / stem
            shutil.rmtree(basetemp, ignore_errors=True)
            basetemp.mkdir(parents=True, exist_ok=True)
            command = [
                str(args.python),
                "-X",
                "faulthandler",
                "-m",
                "pytest",
                "-vv",
                "--tb=long",
                f"--junitxml={xml_path}",
                f"--basetemp={basetemp}",
                *[str(p.relative_to(root)) for p in batch],
            ]
            env = {
                **os.environ,
                "PYTHONUNBUFFERED": "1",
                "PYTHONFAULTHANDLER": "1",
                "TMPDIR": str(basetemp),
                "NSE_PYTEST_WORKERS": "1",
                "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
            }
            if mypy_typeshed is not None:
                env["NSE_MYPY_CUSTOM_TYPESHED_DIR"] = str(mypy_typeshed)
                env["MYPY_CACHE_DIR"] = str(root / ".mypy_cache")
            print(
                f"START {stem}/{len(batches)} files={len(batch)} first={batch[0].relative_to(root)} last={batch[-1].relative_to(root)}",
                flush=True,
            )
            start = time.monotonic()
            spawn_error = None
            with log_path.open("w", encoding="utf-8", errors="replace") as log:
                try:
                    proc = subprocess.Popen(
                        command,
                        cwd=root,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=(os.name == "posix"),
                    )
                except OSError as exc:
                    spawn_error = f"{type(exc).__name__}: {exc}"
                    rc = -98 if getattr(exc, "errno", None) == 107 else -99
                else:
                    while True:
                        try:
                            rc = proc.wait(timeout=30)
                            break
                        except subprocess.TimeoutExpired:
                            elapsed = int(time.monotonic() - start)
                            snapshot = _resource_snapshot(root, proc.pid)
                            print(
                                f"HEARTBEAT {stem} elapsed={elapsed}s snapshot={json.dumps(snapshot, separators=(',', ':'))}",
                                flush=True,
                            )
                            if elapsed >= args.timeout:
                                if os.name == "posix":
                                    try:
                                        os.killpg(proc.pid, signal.SIGTERM)
                                    except ProcessLookupError:
                                        pass
                                else:
                                    proc.terminate()
                                try:
                                    proc.wait(timeout=10)
                                except subprocess.TimeoutExpired:
                                    if os.name == "posix":
                                        try:
                                            os.killpg(proc.pid, signal.SIGKILL)
                                        except ProcessLookupError:
                                            pass
                                    else:
                                        proc.kill()
                                    proc.wait()
                                rc = 124
                                break
            elapsed = round(time.monotonic() - start, 2)
            counts = junit_counts(xml_path)
            rec = {
                "batch": stem,
                "category": category,
                "returncode": rc,
                "spawn_error": spawn_error,
                "elapsed_seconds": elapsed,
                "counts": counts,
                "files": [str(p.relative_to(root)) for p in batch],
                "command": command,
                "log": str(log_path),
                "xml": str(xml_path) if xml_path.exists() else None,
            }
            done_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
            records.append(rec)
            shutil.rmtree(basetemp, ignore_errors=True)
            print(
                f"DONE {stem} rc={rc} elapsed={elapsed}s counts={counts} log={log_path}", flush=True
            )
            if rc == -98:
                print(
                    "HALT: venv process spawn reports FUSE transport endpoint disconnected; checkpoint saved",
                    flush=True,
                )
                stopped_on_mount = True
                break
        if stopped_on_mount:
            break
    # Aggregate every completed JUnit, but distinguish partial/incomplete from full.
    total = {
        k: sum(r["counts"].get(k, 0) for r in records)
        for k in ("tests", "passed", "failures", "errors", "skipped")
    }
    expected_batches = sum(len(batches) for batches in batch_plan.values())
    all_batches_attempted = len(records) == expected_batches and not stopped_on_mount
    junit_paths = list(result_dir.rglob("*.xml"))
    row_count = write_inventory(root, junit_paths, result_dir / "inventory", collected_path)
    inventory_summary = json.loads(
        (result_dir / "inventory" / "test_inventory_summary.json").read_text(encoding="utf-8")
    )
    inventory_results = inventory_summary.get("results", {})
    tests_accounted = (
        row_count == collected_payload.get("collected_count")
        and inventory_results.get("not_run", 0) == 0
        and inventory_results.get("unmatched_junit", 0) == 0
    )
    execution_faults = [r for r in records if r.get("returncode") not in (0, 1)]
    execution_complete = all_batches_attempted and tests_accounted and not execution_faults
    suite_green = execution_complete and total["failures"] == total["errors"] == 0
    summary = {
        **git_state(root),
        "collected_test_file_count": len(files),
        "collected_test_count": collected_payload.get("collected_count"),
        "expected_batches": expected_batches,
        "completed_batch_records": len(records),
        "all_batches_attempted": all_batches_attempted,
        "all_tests_accounted_for_by_junit": tests_accounted,
        "execution_complete": execution_complete,
        "suite_green_excluding_explicit_skips": suite_green,
        "halted_on_mount_disconnect": stopped_on_mount,
        "inventory_results": inventory_results,
        "totals": total,
        "execution_faults": execution_faults,
        "batches": records,
    }
    (result_dir / "aggregate.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"AGGREGATE {json.dumps(total)} execution_complete={execution_complete} suite_green={suite_green} inventory_rows={row_count} report={result_dir / 'aggregate.json'}",
        flush=True,
    )
    return 0 if suite_green else 2


if __name__ == "__main__":
    raise SystemExit(run())
