"""Incoming strategy queue with atomic claims, leases, dead-letter, health.

Fixes D4: v1.0.0 `claim()` was a no-op (double-processing possible). Claims
here are POSIX-atomic renames into a claims namespace, with a lease sidecar,
stale-lease reclaim, content archive (exact original bytes preserved — D2),
and queue health counters.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class QueueManager:
    def __init__(
        self,
        incoming_dir: Path | str = "data/strategy_research/incoming",
        processed_dir: Path | str = "data/strategy_research/processed",
        rejected_dir: Path | str = "data/strategy_research/rejected",
        claims_dir: Path | str = "data/strategy_research/claims",
        dead_letter_dir: Path | str = "data/strategy_research/dead_letter",
        archive_dir: Path | str = "data/strategy_research/archive",
        lease_seconds: int = 300,
        max_attempts: int = 3,
    ) -> None:
        self.incoming_dir = Path(incoming_dir)
        self.processed_dir = Path(processed_dir)
        self.rejected_dir = Path(rejected_dir)
        self.claims_dir = Path(claims_dir)
        self.dead_letter_dir = Path(dead_letter_dir)
        self.archive_dir = Path(archive_dir)
        self.lease_seconds = lease_seconds
        self.max_attempts = max_attempts
        for d in (
            self.incoming_dir,
            self.processed_dir,
            self.rejected_dir,
            self.claims_dir,
            self.dead_letter_dir,
            self.archive_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    # ---- listing / claiming ----

    def list_incoming(self) -> List[Path]:
        return sorted(self.incoming_dir.glob("*.json"))

    def claim(self, path: Path, worker_id: str = "worker") -> Optional[Path]:
        """Atomically claim a file. Returns the claim path, or None if lost.

        POSIX rename is atomic: exactly one of any concurrent claimers wins.
        """
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        claim_path = self.claims_dir / f"{path.stem}.claim-{worker_id}-{ts}.json"
        try:
            os.rename(path, claim_path)
        except OSError:
            return None  # someone else claimed it (or it vanished)
        sidecar = claim_path.with_suffix(".lease.json")
        sidecar.write_text(
            json.dumps(
                {
                    "original_name": path.name,
                    "worker_id": worker_id,
                    "claimed_at": ts,
                    "attempt": self._attempt_of(path) + 1,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return claim_path

    def _attempt_of(self, path: Path) -> int:
        meta = path.with_suffix(path.suffix + ".meta.json")
        if meta.exists():
            try:
                return int(json.loads(meta.read_text(encoding="utf-8")).get("attempt", 0))
            except Exception:
                return 0
        return 0

    def reclaim_stale(self) -> List[Path]:
        """Return stale claims to incoming, or dead-letter after max_attempts."""
        reclaimed: List[Path] = []
        now = time.time()
        for lease in sorted(self.claims_dir.glob("*.lease.json")):
            claim_path = lease.with_name(lease.name.replace(".lease.json", ".json"))
            try:
                info = json.loads(lease.read_text(encoding="utf-8"))
            except Exception:
                continue
            claimed_at = info.get("claimed_at", "")
            try:
                claimed_ts = (
                    datetime.strptime(claimed_at, "%Y%m%dT%H%M%S.%fZ")
                    .replace(tzinfo=timezone.utc)
                    .timestamp()
                )
            except Exception:
                claimed_ts = 0.0
            if now - claimed_ts <= self.lease_seconds:
                continue
            attempt = int(info.get("attempt", 1))
            if not claim_path.exists():
                lease.unlink(missing_ok=True)
                continue
            if attempt >= self.max_attempts:
                dest = self.dead_letter_dir / claim_path.name
                os.rename(claim_path, dest)
                (dest.with_suffix(".reason.txt")).write_text(
                    f"dead-lettered after {attempt} attempts (stale leases)", encoding="utf-8"
                )
                lease.unlink(missing_ok=True)
            else:
                back = self.incoming_dir / info.get("original_name", claim_path.name)
                meta = back.with_suffix(back.suffix + ".meta.json")
                meta.write_text(json.dumps({"attempt": attempt}), encoding="utf-8")
                os.rename(claim_path, back)
                lease.unlink(missing_ok=True)
                reclaimed.append(back)
        return reclaimed

    # ---- completion paths ----

    def archive_original(self, path: Path) -> Tuple[str, Path]:
        """Preserve exact original bytes under their SHA-256 (content integrity)."""
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        dest = self.archive_dir / f"{sha}.json"
        if not dest.exists():
            dest.write_bytes(data)
        return sha, dest

    def complete(
        self,
        claim_path: Path,
        strategy_id: str,
        version: str,
        original_sha256: str,
    ) -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = self.processed_dir / f"{strategy_id}_v{version}_{ts}.json"
        os.rename(claim_path, dest)
        (dest.with_suffix(".content.txt")).write_text(
            f"original_sha256={original_sha256}\n", encoding="utf-8"
        )
        for lease in claim_path.parent.glob(claim_path.stem + "*.lease.json"):
            lease.unlink(missing_ok=True)
        return dest

    def reject(self, claim_path: Path, reason: str, code: str = "REJECTED") -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = self.rejected_dir / f"{claim_path.stem}_{code}_{ts}.json"
        os.rename(claim_path, dest)
        (dest.with_suffix(".reason.txt")).write_text(f"{code}\n{reason}\n", encoding="utf-8")
        for lease in claim_path.parent.glob(claim_path.stem + "*.lease.json"):
            lease.unlink(missing_ok=True)
        return dest

    def write_package(self, package: dict, filename: Optional[str] = None) -> Path:
        """Push a package into the incoming queue (Grok drop / tests)."""
        if filename is None:
            sid = package.get("strategy_id", "UNKNOWN")
            filename = f"{sid}.json"
        dest = self.incoming_dir / filename
        with open(dest, "w", encoding="utf-8") as f:
            json.dump(package, f, indent=2, ensure_ascii=False)
        return dest

    # ---- health ----

    def health(self) -> Dict[str, Any]:
        def oldest_age(directory: Path) -> Optional[float]:
            times = [p.stat().st_mtime for p in directory.glob("*.json")]
            return round(time.time() - min(times), 3) if times else None

        return {
            "incoming_count": len(self.list_incoming()),
            "claimed_count": len(list(self.claims_dir.glob("*.json"))),
            "processed_count": len(list(self.processed_dir.glob("*.json"))),
            "rejected_count": len(list(self.rejected_dir.glob("*.json"))),
            "dead_letter_count": len(list(self.dead_letter_dir.glob("*.json"))),
            "archived_count": len(list(self.archive_dir.glob("*.json"))),
            "oldest_incoming_age_seconds": oldest_age(self.incoming_dir),
            "lease_seconds": self.lease_seconds,
            "max_attempts": self.max_attempts,
        }
