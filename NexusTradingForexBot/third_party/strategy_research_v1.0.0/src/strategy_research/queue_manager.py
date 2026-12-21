"""Incoming strategy queue management (file-system based)."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple


class QueueManager:
    """
    Manages the incoming, processed, and rejected directories.
    Detects new JSON packages and moves them after processing.
    """

    def __init__(
        self,
        incoming_dir: Path | str = "data/incoming",
        processed_dir: Path | str = "data/processed",
        rejected_dir: Path | str = "data/rejected",
    ):
        self.incoming_dir = Path(incoming_dir)
        self.processed_dir = Path(processed_dir)
        self.rejected_dir = Path(rejected_dir)
        for d in (self.incoming_dir, self.processed_dir, self.rejected_dir):
            d.mkdir(parents=True, exist_ok=True)

    def list_incoming(self) -> List[Path]:
        """Return sorted list of .json files in the incoming directory."""
        files = sorted(self.incoming_dir.glob("*.json"))
        return files

    def claim(self, path: Path) -> Path:
        """Mark a file as being processed (optional rename to .processing)."""
        return path

    def move_to_processed(self, path: Path, strategy_id: str, version: str) -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest_name = f"{strategy_id}_v{version}_{ts}.json"
        dest = self.processed_dir / dest_name
        shutil.move(str(path), str(dest))
        return dest

    def move_to_rejected(self, path: Path, reason: str) -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        stem = path.stem
        dest_name = f"{stem}_REJECTED_{ts}.json"
        dest = self.rejected_dir / dest_name
        # Preserve original + write rejection sidecar
        shutil.copy2(str(path), str(dest))
        reason_file = dest.with_suffix(".reason.txt")
        reason_file.write_text(reason, encoding="utf-8")
        path.unlink(missing_ok=True)
        return dest

    def write_package(self, package: dict, filename: Optional[str] = None) -> Path:
        """Write a package into the incoming queue (for testing / push model)."""
        if filename is None:
            sid = package.get("strategy_id", "UNKNOWN")
            filename = f"{sid}.json"
        dest = self.incoming_dir / filename
        with open(dest, "w", encoding="utf-8") as f:
            json.dump(package, f, indent=2, ensure_ascii=False)
        return dest
