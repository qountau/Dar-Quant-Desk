"""s03 -- complete broker symbol-catalogue exporter (FULL dynamic universe).

Owner order PHASE 3: export the COMPLETE catalogue returned by the actual
broker -- never the old fixed nine-pair list. Every row carries the exact
broker name, description, availability, trading permissions and the
production instrument classification. Nothing is invented: rows come from the
terminal's own ``symbols_get`` through the production adapter.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult, ensure_import_path, redact_path

#: MT5 SYMBOL_TRADE_MODE bit values (server contract)
_TRADE_MODE_BITS = {
    0: "DISABLED",
    1: "LONGONLY",
    2: "SHORTONLY",
    3: "CLOSEONLY",
    4: "FULL",
}


def _row_get(row: Any, key: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(key, default)
    return getattr(row, key, default)


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s03_symbol_catalogue",
        title="Complete broker symbol catalogue export (full dynamic universe)",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        ensure_import_path()
        from nexus_scalp.application.live.multi_scanner import instrument_class

        raw = adapter.get_symbol_catalog()
        if not raw:
            res.status = "FAIL"
            res.errors.append(
                "broker returned an EMPTY symbol catalogue -- terminal not "
                "connected or symbols_get failed (see s01, TROUBLESHOOTING.md)"
            )
            res.finished_utc = datetime.now(UTC).isoformat()
            return res

        rows: list[dict[str, Any]] = []
        class_counts: dict[str, int] = {}
        tradable_counts: dict[str, int] = {}
        for row in raw:
            name = _row_get(row, "name")
            if not name:
                continue
            trade_mode = _row_get(row, "trade_mode")
            cls = instrument_class(str(name))
            entry = {
                "broker_name": str(name),
                "description": _row_get(row, "description", ""),
                "path": redact_path(_row_get(row, "path", "")),
                "instrument_class": cls,
                "visible": bool(_row_get(row, "visible", False)),
                "select_allowed": bool(_row_get(row, "select", True)),
                "trade_mode_code": trade_mode,
                "trade_permission": _TRADE_MODE_BITS.get(trade_mode, str(trade_mode)),
                "tradable_full": trade_mode == 4,
                "digits": _row_get(row, "digits"),
                "point": _row_get(row, "point"),
                "spread": _row_get(row, "spread"),
                "trade_contract_size": _row_get(row, "trade_contract_size"),
                "volume_min": _row_get(row, "volume_min"),
                "volume_max": _row_get(row, "volume_max"),
                "volume_step": _row_get(row, "volume_step"),
                "trade_stops_level": _row_get(row, "trade_stops_level"),
                "trade_freeze_level": _row_get(row, "trade_freeze_level"),
                "currency_base": _row_get(row, "currency_base"),
                "currency_profit": _row_get(row, "currency_profit"),
                "currency_margin": _row_get(row, "currency_margin"),
            }
            rows.append(entry)
            class_counts[cls] = class_counts.get(cls, 0) + 1
            if entry["tradable_full"]:
                tradable_counts[cls] = tradable_counts.get(cls, 0) + 1

        csv_path = writer.write_csv("broker_symbol_catalogue", rows)
        res.csv_exports.append(str(csv_path.relative_to(writer.root)) if csv_path else "")
        res.details = {
            "total_broker_symbols": len(rows),
            "class_counts": dict(sorted(class_counts.items())),
            "fully_tradable_counts": dict(sorted(tradable_counts.items())),
            "note": (
                "Classification is the production instrument_class() seam "
                "(application/live/multi_scanner.py). 'OTHER' rows are labelled "
                "and never forced into a wrong class. No instrument is invented."
            ),
        }
        ctx["catalogue_rows"] = rows  # in-memory hand-off to later stages
        res.status = "PASS" if rows else "FAIL"
        if len(rows) < 5:
            res.warnings.append(
                f"catalogue has only {len(rows)} symbols -- unusually small "
                f"broker offering; verify the terminal's Market Watch/symbol "
                f"settings"
            )
    except Exception as exc:
        res.errors.append(f"catalogue export crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
