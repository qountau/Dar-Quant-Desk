"""s04 -- contract-specification exporter + scanner eligibility reasons.

For every catalogue instrument: exact broker contract specifications from the
production ``get_symbol_snapshot`` seam, joined with the production
MultiInstrumentScanner's structural-eligibility verdict and REJECTION REASON
(owner order PHASE 3: "any eligibility rejection reason").
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult, ensure_import_path, redact_path


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s04_contract_specs",
        title="Contract specifications + scanner eligibility per instrument",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        ensure_import_path()
        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

        rows = ctx.get("catalogue_rows")
        if rows is None:
            res.status = "SKIPPED"
            res.errors.append("no catalogue from s03 -- run s03 first")
            res.finished_utc = datetime.now(UTC).isoformat()
            return res

        # production scanner discovery gives the eligibility verdicts + reasons
        scanner = MultiInstrumentScanner(adapter, max_instruments=4096)
        discovery = scanner.discover()
        registry = getattr(scanner, "registry", {}) or {}

        spec_rows: list[dict[str, Any]] = []
        spec_failures: list[dict[str, Any]] = []
        for entry in rows:
            name = entry["broker_name"]
            try:
                snap = adapter.get_symbol_snapshot(name)
                spec = getattr(snap, "spec", None) or {}
                if not getattr(snap, "available", False) or not spec:
                    spec_failures.append(
                        {"symbol": name, "error": getattr(snap, "error_state", "unavailable")}
                    )
                    continue
                state = registry.get(name)
                spec_rows.append(
                    {
                        "broker_name": name,
                        "instrument_class": entry["instrument_class"],
                        "digits": spec.get("digits"),
                        "point": spec.get("point"),
                        "trade_tick_size": spec.get("trade_tick_size"),
                        "trade_tick_value": spec.get("trade_tick_value"),
                        "trade_contract_size": spec.get("trade_contract_size"),
                        "volume_min": spec.get("volume_min"),
                        "volume_max": spec.get("volume_max"),
                        "volume_step": spec.get("volume_step"),
                        "trade_stops_level": spec.get("trade_stops_level"),
                        "trade_freeze_level": spec.get("trade_freeze_level"),
                        "currency_profit": spec.get("currency_profit"),
                        "eligible": bool(getattr(state, "eligible", False)) if state else None,
                        "state": str(getattr(state, "state", "")) if state else "",
                        "rejection_reason": str(getattr(state, "reason", "")) if state else "",
                    }
                )
            except Exception as exc:
                spec_failures.append({"symbol": name, "error": str(exc)})

        csv_path = writer.write_csv("contract_specifications", spec_rows)
        if csv_path:
            res.csv_exports.append(str(csv_path.relative_to(writer.root)))
        fail_csv = writer.write_csv("contract_spec_failures", spec_failures)
        if fail_csv:
            res.csv_exports.append(str(fail_csv.relative_to(writer.root)))

        eligible_count = sum(1 for r in spec_rows if r["eligible"])
        rejected: dict[str, int] = {}
        for r in spec_rows:
            if r["eligible"] is False:
                reason = r["rejection_reason"] or r["state"] or "unspecified"
                rejected[reason] = rejected.get(reason, 0) + 1
        res.details = {
            "specs_exported": len(spec_rows),
            "spec_failures": len(spec_failures),
            "eligible_count": eligible_count,
            "rejection_reason_histogram": dict(sorted(rejected.items())),
            "scanner_discovery_summary": discovery.get("summary", discovery.get("discovered", {})),
            "note": (
                "Eligibility verdicts and rejection reasons come from the "
                "production MultiInstrumentScanner discovery (structural "
                "eligibility: tradable, digits/point sane, etc.) -- not a "
                "commissioning re-implementation."
            ),
        }
        res.status = "PASS" if spec_rows else "FAIL"
        if spec_failures:
            res.warnings.append(
                f"{len(spec_failures)} symbols returned no specification "
                f"(exported to contract_spec_failures.csv)"
            )
        ctx["scanner"] = scanner
        ctx["scanner_discovery"] = discovery
    except Exception as exc:
        res.errors.append(f"contract spec export crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
