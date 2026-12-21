#!/usr/bin/env python3
"""Collect pytest node IDs without running tests and save auditable JSON."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import pytest


class Collector:
    def __init__(self, output: Path) -> None:
        self.output = output
        self.items: list[dict[str, Any]] = []
        self.errors: list[str] = []
        self.exitstatus: int | None = None

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            self.items.append({"nodeid": item.nodeid, "path": item.path.as_posix()})

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.errors.append(f"{report.nodeid}: {report.longrepr}")

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        self.exitstatus = int(exitstatus)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "pytest_exit_code": self.exitstatus,
            "collection_errors": self.errors,
            "collected_count": len(self.items),
            "items": self.items,
        }
        self.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("paths", nargs="*", default=["tests"])
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output.resolve()
    os.chdir(root)
    plugin = Collector(output)
    code = pytest.main(["--collect-only", "-q", *args.paths], plugins=[plugin])
    # The hook writes the inventory even when collection fails; propagate pytest's
    # nonzero status so callers cannot mistake a partial manifest for valid.
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
