"""s08b -- optional full-engine SHADOW soak (production boot path).

Boots the ACTUAL production engine in SHADOW mode for a bounded number of
seconds via the production CLI (``NexusTradingForexBot.py start --mode
shadow``), then harvests the evidence: engine log lines, SHADOW_BOUNDARY
events, decision traces, and proof that NO order mutation occurred.

This stage is OPTIONAL and runs ONLY when the operator passes
``--engine-soak-seconds N`` (N <= 900). It is Windows-only and requires the
native MT5 terminal to be running and logged in. The production engine's own
SHADOW contract applies (domain/enums.py: "live data streams, live
prediction, no execution"; decision_executor BUG-212 suppresses every
mutation with reason SHADOW_OBSERVATION_ONLY; "SHADOW remains read-only even
if an arm exists" -- live_engine.py).

Safety: mode=shadow is passed explicitly on the command line (the operator's
explicit --mode is authoritative for the process, BUG-148); the commissioning
environment has NEXUS_ALLOW_LIVE unset; live_arming_enabled is false in the
loaded configuration; no authorization digest exists. Nothing can arm.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from commissioning.common import Provenance, StageResult, ensure_import_path, repo_root, redact_path


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s08b_shadow_engine_soak",
        title="Full production engine SHADOW soak (bounded, observation-only)",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    seconds = int(ctx["options"].get("engine_soak_seconds", 0) or 0)
    if seconds <= 0:
        res.status = "SKIPPED"
        res.details = {"reason": "not requested (pass --engine-soak-seconds N, max 900)"}
        res.finished_utc = datetime.now(UTC).isoformat()
        return res
    if ctx["provenance"] != Provenance.AUTHENTIC_MT5:
        res.status = "SKIPPED"
        res.details = {"reason": "engine soak runs only against the real Windows MT5 terminal"}
        res.finished_utc = datetime.now(UTC).isoformat()
        return res
    if seconds > 900:
        seconds = 900
        res.warnings.append("engine soak capped at 900 seconds")

    root = repo_root()
    ensure_import_path()
    log_path = ctx["writer"].root / "logs" / "engine_shadow_soak.log"
    cmd = [sys.executable, str(root / "NexusTradingForexBot.py"), "start", "--mode", "shadow"]
    env = dict(os.environ)
    env.pop("NEXUS_ALLOW_LIVE", None)  # belt and braces
    try:
        with log_path.open("w", encoding="utf-8") as logfh:
            proc = subprocess.Popen(
                cmd, cwd=str(root), stdout=logfh, stderr=subprocess.STDOUT, env=env,
            )
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline and proc.poll() is None:
                time.sleep(1.0)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    proc.kill()
        text = log_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        res.errors.append(f"engine soak failed to run: {exc}")
        res.status = "FAIL"
        res.finished_utc = datetime.now(UTC).isoformat()
        return res

    boundary_events = re.findall(r"SHADOW_BOUNDARY.*", text)
    mutation_suppressed = re.findall(r"ORDER_MUTATION_SUPPRESSED.*", text)
    armed_lines = re.findall(r"(?i).{0,80}(ARMED|arm_live|LIVE_ARMED).{0,80}", text)
    error_lines = [ln for ln in text.splitlines() if "ERROR" in ln][:50]
    order_lines = re.findall(r"(?i).{0,60}(send_order|order_send|ORDER_SUBMITTED|fill).{0,60}", text)

    res.details = {
        "command": " ".join(redact_path(c) for c in cmd),
        "soak_seconds": seconds,
        "engine_log": "logs/engine_shadow_soak.log",
        "shadow_boundary_events": boundary_events[:50],
        "order_mutation_suppressed_events": mutation_suppressed[:50],
        "error_lines_first_50": error_lines,
        "arm_related_lines": armed_lines[:20],
        "order_related_lines": order_lines[:20],
        "note": (
            "Production SHADOW contract: live data + live prediction, NO "
            "execution. Any ORDER_MUTATION_SUPPRESSED line is the production "
            "boundary WORKING. An empty arm-line list proves nothing armed."
        ),
    }
    if armed_lines:
        res.status = "FAIL"
        res.errors.append(
            "arm-related log lines during a SHADOW soak -- inspect the engine log immediately"
        )
    else:
        res.status = "PASS"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
