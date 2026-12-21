"""Small, testable status protocol shared by the local bridge and MT5 monitor."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any


def terminal_key(executable_path: str) -> str:
    """Stable, non-secret per-install key; terminal paths are case-insensitive on Windows."""
    normalized = os.path.normcase(os.path.abspath(executable_path)).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def safe_text(value: Any) -> str:
    """Keep shared status files one-line and delimiter-safe."""
    return str(value or "").replace("|", "/").replace("\r", " ").replace("\n", " ").strip()


def encode_chart_status(status: dict[str, Any]) -> str:
    """Format the fixed, non-secret pipe-delimited line consumed by MQL5."""
    state = safe_text(status.get("state", "DISCONNECTED")).upper()
    mode = safe_text(status.get("mode", "UNKNOWN")).upper()
    broker = safe_text(status.get("company", ""))
    server = safe_text(status.get("server", ""))
    login = safe_text(status.get("login", ""))
    symbols = int(status.get("tradeable_symbol_count", 0) or 0)
    heartbeat = int(status.get("heartbeat_epoch", 0) or 0)
    return f"{state}|{mode}|{broker}|{server}|{login}|{symbols}|{heartbeat}\n"


def replace_with_retry(temp_path: Path, path: Path, retries: int = 8) -> None:
    """Retry transient Windows sharing violations while the MT5 chart reads a file."""
    attempts = max(1, retries)
    for attempt in range(attempts):
        try:
            os.replace(temp_path, path)
            return
        except PermissionError:
            if attempt + 1 >= attempts:
                raise
            time.sleep(0.025)


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    """Atomic replace prevents the chart monitor/API reading a partial snapshot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    replace_with_retry(temp_path, path)


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None
