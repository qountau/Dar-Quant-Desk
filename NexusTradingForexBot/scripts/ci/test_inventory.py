#!/usr/bin/env python3
"""Inventory Python tests and merge pytest JUnit results into a truthful CSV/JSON.

Inventory is heuristic for static requirements, but identifiers/results/runtime
come from pytest collection/JUnit. Missing JUnit means NOT RUN/NOT VERIFIED,
never a pass. The scanner does not import test modules or alter the test set.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

CATEGORIES = (
    "fast_unit",
    "integration",
    "database",
    "ml_torch",
    "cli_subprocess",
    "security",
    "windows_mt5",
    "external_data",
)


def discover_files(root: Path) -> list[Path]:
    tests = root / "tests"
    found = set(tests.rglob("test_*.py")) | set(tests.rglob("*_test.py"))
    return sorted(p for p in found if p.is_file() and "__pycache__" not in p.parts)


def classify_file(path: Path, source: str = "") -> tuple[str, list[str]]:
    key = path.as_posix().lower()
    text = source[:200_000].lower()
    # Primary groups are driven by the directory/name contract rather than
    # incidental prose mentions (e.g. a UI copy string saying “MT5”).
    # Source is only consulted for explicit platform/dependency declarations.
    has_windows = (
        any(x in key for x in ("/windows/", "mt5", "native_cert"))
        or "import metatrader5" in text
        or 'sys.platform == "win32"' in text
    )
    has_security = any(
        x in key
        for x in (
            "security",
            "auth",
            "permission",
            "csrf",
            "injection",
            "secret",
            "failclosed",
            "authorization",
        )
    )
    has_database = any(
        x in key
        for x in (
            "/database/",
            "postgres",
            "postgresql",
            "sqlite",
            "_pg",
            "audit_db",
            "migration",
            "persistence",
        )
    )
    has_ml = any(
        x in key
        for x in (
            "model",
            "training",
            "torch",
            "70d",
            "60d",
            "50d",
            "attention",
            "calibration",
            "walk_forward",
            "scaler",
            "tensor",
        )
    )
    has_cli = any(
        x in key
        for x in (
            "/cli/",
            "_cli",
            "cli_",
            "subprocess",
            "local_gate",
            "check_local",
            "command_line",
            "spawn",
            "forensic_cli",
            "gate_bypass_detection",
        )
    )
    has_external = any(
        x in key
        for x in (
            "external_data",
            "real_market",
            "market_history",
            "live_data",
            "provider_history",
            "historical_ticks",
            "market_data",
            "marketdata",
            "data_ingest",
            "history_reconstruction",
            "data_lineage",
            "broker_history",
            "tick",
            "price_feed",
            "provider_routing",
            "provider_lifecycle",
        )
    )
    has_integration = any(x in key for x in ("/integration/", "/e2e/", "/manual/", "/performance/"))
    tags: list[str] = []
    for enabled, tag in (
        (has_windows, "windows_mt5"),
        (has_security, "security"),
        (has_database, "database"),
        (has_ml, "ml_torch"),
        (has_cli, "cli_subprocess"),
        (has_external, "external_data"),
        (has_integration, "integration"),
    ):
        if enabled:
            tags.append(tag)
    if has_windows:
        category = "windows_mt5"
    elif has_security:
        category = "security"
    elif has_database:
        category = "database"
    elif has_ml:
        category = "ml_torch"
    elif has_external:
        category = "external_data"
    elif has_cli:
        category = "cli_subprocess"
    elif has_integration:
        category = "integration"
    else:
        category = "fast_unit"
    return category, sorted(set(tags))


def static_requirements(path: Path, source: str) -> tuple[str, str, str]:
    imports: set[str] = set()
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
    except SyntaxError:
        imports.add("<AST_PARSE_ERROR>")
    deps = sorted(
        x
        for x in imports
        if x
        not in {
            "__future__",
            "argparse",
            "asyncio",
            "base64",
            "collections",
            "concurrent",
            "contextlib",
            "copy",
            "csv",
            "ctypes",
            "datetime",
            "decimal",
            "enum",
            "functools",
            "hashlib",
            "hmac",
            "importlib",
            "io",
            "itertools",
            "json",
            "logging",
            "math",
            "multiprocessing",
            "operator",
            "os",
            "pathlib",
            "pickle",
            "platform",
            "random",
            "re",
            "shutil",
            "signal",
            "socket",
            "sqlite3",
            "statistics",
            "string",
            "subprocess",
            "sys",
            "tempfile",
            "threading",
            "time",
            "types",
            "typing",
            "unittest",
            "urllib",
            "uuid",
            "warnings",
            "weakref",
            "xml",
            "zipfile",
        }
    )
    text = (path.as_posix() + "\n" + source).lower()
    resources: list[str] = []
    env_names = sorted(set(re.findall(r"\b[A-Z][A-Z0-9_]{3,}\b", source)))
    if any(x in text for x in ("nse_pg_test_url", "postgres", "postgresql")):
        resources.append("PostgreSQL service/URL where the PostgreSQL arm is enabled")
    if any(x in text for x in ("metatrader5", "mt5", "terminal64", "scripts/windows")):
        resources.append(
            "Windows/MT5 terminal for live acceptance; unit tests may use isolated mocks"
        )
    if any(x in text for x in ("artifacts/models", ".pt", "model.scaler", "champion")):
        resources.append(
            "Local champion/model/data artifact; absent artifacts should remain NOT VERIFIED"
        )
    if any(x in text for x in ("httpx", "requests.", "urllib.request", "socket.create_connection")):
        resources.append("Network/provider endpoint only when explicitly configured by test")
    if any(
        x in text for x in ("market_history", "historical_ticks", "real_market_data", "tick_data")
    ):
        resources.append("Genuine market history/tick store; no synthetic production evidence")
    if not resources:
        resources.append("None inferred statically; inspect test skip reasons and fixtures")
    category, _ = classify_file(path, source)
    expected = {
        "fast_unit": "Linux/Python; isolated fixtures; one process",
        "integration": "Linux/Python integration stack; live services only when explicitly configured",
        "database": "SQLite locally; PostgreSQL arms require NSE_PG_TEST_URL and migrated test DB",
        "ml_torch": "Python 3.11 + NumPy/Polars/PyTorch; CPU threads bounded; real artifacts required only where test says so",
        "cli_subprocess": "Python 3.11 venv, source PYTHONPATH, bounded child process, SSD-backed TMPDIR",
        "security": "Linux/Python isolated principals/fixtures; never real credentials",
        "windows_mt5": "Static/unit contracts on Linux; real Windows 11 + read-only MT5 terminal for owner acceptance",
        "external_data": "Configured provider/store and genuine data; otherwise explicit NOT VERIFIED/skip",
    }[category]
    return (
        ",".join(deps),
        "; ".join(resources),
        expected + ("; env: " + ",".join(env_names[:12]) if env_names else ""),
    )


def _failure_class(case: ET.Element, status: str, message: str) -> str:
    blob = (message + " " + " ".join(x.attrib.get("message", "") for x in case)).lower()
    if status in {"passed", "skipped", "xfailed", "xpassed"}:
        return "none"
    if any(w in blob for w in ("timeout", "timed out", "deadline")):
        return "timeout"
    if any(w in blob for w in ("no module named", "module not found", "not installed")):
        return "missing_dependency"
    if any(
        w in blob
        for w in ("connection refused", "postgres", "database unavailable", "nse_pg_test_url")
    ):
        return "external_database_or_service"
    if any(
        w in blob
        for w in ("artifact not present", "not present on this machine", "data file absent")
    ):
        return "missing_external_artifact"
    return "assertion_or_runtime_failure"


def read_junit(xml_paths: list[Path]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for xml_path in sorted(xml_paths, key=lambda p: p.stat().st_mtime if p.exists() else 0):
        if not xml_path.is_file():
            continue
        try:
            root = ET.parse(xml_path).getroot()
        except (OSError, ET.ParseError):
            continue
        for case in root.iter("testcase"):
            classname = case.attrib.get("classname", "")
            name = case.attrib.get("name", "")
            test_id = f"{classname}::{name}"
            failure = case.find("failure")
            error = case.find("error")
            skipped = case.find("skipped")
            if error is not None:
                status, message = "error", error.attrib.get("message", "")
            elif failure is not None:
                status, message = "failed", failure.attrib.get("message", "")
            elif skipped is not None:
                status, message = "skipped", skipped.attrib.get("message", "")
            else:
                status, message = "passed", ""
            result.append(
                {
                    "test_id": test_id,
                    "classname": classname,
                    "name": name,
                    "actual_result": status,
                    "runtime_seconds": float(case.attrib.get("time", 0.0) or 0.0),
                    "failure_classification": _failure_class(case, status, message),
                    "skip_or_failure_reason": message,
                    "evidence_file": str(xml_path),
                }
            )
    return result


def build_inventory(
    root: Path, junit_paths: list[Path], collected_path: Path | None = None
) -> list[dict[str, Any]]:
    junit = read_junit(junit_paths)
    rows: list[dict[str, Any]] = []
    discovered = discover_files(root)
    by_file = {p.stem: p for p in discovered}
    source_cache: dict[Path, str] = {}
    metadata_cache: dict[str, tuple[str, list[str], str, str, str]] = {}

    def metadata(rel: str, path: Path) -> tuple[str, list[str], str, str, str]:
        if rel not in metadata_cache:
            source = ""
            if path.is_file():
                if path not in source_cache:
                    source_cache[path] = path.read_text(encoding="utf-8", errors="replace")
                source = source_cache[path]
            category, tags = classify_file(Path(rel), source)
            dependencies, external, expected = static_requirements(Path(rel), source)
            metadata_cache[rel] = (category, tags, dependencies, external, expected)
        return metadata_cache[rel]

    if collected_path and collected_path.is_file():
        collected_payload = json.loads(collected_path.read_text(encoding="utf-8"))
        collected_items = collected_payload.get("items", [])
        observed: set[int] = set()
        for item in collected_items:
            nodeid = item["nodeid"]
            rel = nodeid.split("::", 1)[0]
            path = (root / rel).resolve()
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                rel = Path(rel).as_posix()
                path = root / rel
            module = Path(rel).with_suffix("").as_posix().replace("/", ".")
            name = nodeid.split("::")[-1]
            match_index = next(
                (
                    i
                    for i, entry in enumerate(junit)
                    if i not in observed
                    and entry["name"] == name
                    and (
                        entry["classname"] == module or entry["classname"].startswith(module + ".")
                    )
                ),
                None,
            )
            if match_index is not None:
                observed.add(match_index)
                outcome = {
                    k: v for k, v in junit[match_index].items() if k not in {"classname", "name"}
                }
            else:
                outcome = {
                    "test_id": nodeid,
                    "actual_result": "not_run",
                    "runtime_seconds": 0.0,
                    "failure_classification": "not_executed_or_no_matching_junit",
                    "skip_or_failure_reason": "No matching testcase in the supplied JUnit files; this is not a pass.",
                    "evidence_file": "",
                }
            category, tags, dependencies, external, expected = metadata(rel, path)
            rows.append(
                {
                    **outcome,
                    "test_id": nodeid,
                    "file": rel,
                    "category": category,
                    "tags": ",".join(tags),
                    "required_dependencies_inferred": dependencies,
                    "external_resource_requirements_inferred": external,
                    "expected_environment_inferred": expected,
                }
            )
        # Any JUnit cases absent from the collection manifest are retained and
        # explicitly marked as unmatched rather than silently dropped.
        for i, outcome in enumerate(junit):
            if i in observed:
                continue
            rows.append(
                {
                    **outcome,
                    "actual_result": "unmatched_junit",
                    "failure_classification": "not_in_collection_manifest",
                    "file": "",
                    "category": "unclassified",
                    "tags": "",
                    "required_dependencies_inferred": "",
                    "external_resource_requirements_inferred": "",
                    "expected_environment_inferred": "Collection manifest missing this JUnit case.",
                }
            )
    else:
        for outcome in junit:
            module = outcome["classname"].split(".")
            path = by_file.get(module[-1])
            rel = path.relative_to(root).as_posix() if path else ""
            category, tags, dependencies, external, expected = (
                metadata(rel, path) if path else metadata(rel, root / rel)
            )
            rows.append(
                {
                    **outcome,
                    "file": rel,
                    "category": category,
                    "tags": ",".join(tags),
                    "required_dependencies_inferred": dependencies,
                    "external_resource_requirements_inferred": external,
                    "expected_environment_inferred": expected,
                }
            )
    return rows


def write_inventory(
    root: Path, junit_paths: list[Path], output_dir: Path, collected_path: Path | None = None
) -> int:
    rows = build_inventory(root, junit_paths, collected_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "test_inventory.csv"
    json_path = output_dir / "test_inventory.json"
    fields = [
        "test_id",
        "file",
        "category",
        "tags",
        "required_dependencies_inferred",
        "external_resource_requirements_inferred",
        "expected_environment_inferred",
        "actual_result",
        "runtime_seconds",
        "failure_classification",
        "skip_or_failure_reason",
        "evidence_file",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})
    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    counts: dict[str, int] = {}
    for row in rows:
        key = row["actual_result"]
        counts[key] = counts.get(key, 0) + 1
    summary = {
        "discovered_test_files": len(discover_files(root)),
        "inventory_rows": len(rows),
        "collected_manifest": str(collected_path)
        if collected_path and collected_path.is_file()
        else None,
        "collected_test_count": json.loads(collected_path.read_text(encoding="utf-8")).get(
            "collected_count"
        )
        if collected_path and collected_path.is_file()
        else None,
        "results": counts,
        "sources": [str(p) for p in junit_paths if p.exists()],
        "inventory_scope": "JUnit-observed cases only; missing JUnit is unverified and is not treated as a pass",
    }
    (output_dir / "test_inventory_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--junit-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--collected", type=Path)
    args = parser.parse_args()
    count = write_inventory(
        args.root.resolve(),
        list(args.junit_root.rglob("*.xml")),
        args.out.resolve(),
        args.collected.resolve() if args.collected else None,
    )
    print(
        f"inventory_rows={count} csv={args.out / 'test_inventory.csv'} json={args.out / 'test_inventory.json'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
