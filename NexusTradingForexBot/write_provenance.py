import json
from pathlib import Path

rec = {
    "instrument": "XAUUSD",
    "timeframe": "M1",
    "source_provider": "MetaQuotes-Demo (MetaQuotes Software Corp. built-in MT5 demo server); account number intentionally omitted",
    "acquisition_method": "MetaTrader5 Python package 5.0.6180; mt5.copy_rates_range('XAUUSD', TIMEFRAME_M1, 2026-05-01T00:00Z, 2026-08-18T00:00Z) against running terminal64.exe (MT5 build 6410, 12 Dec 2026)",
    "export_time_utc": "2026-12-15T22:05:00Z",
    "coverage_period_utc": {
        "first_bar": "2026-05-01T01:00:00Z",
        "last_bar": "2026-08-17T22:59:00Z",
        "requested_window": "2026-05-01T00:00:00Z .. 2026-08-18T00:00:00Z",
    },
    "source_timezone_and_conversion": "MT5 rates 'time' is epoch seconds (bar open time); converted with datetime.fromtimestamp(t, tz=UTC); no local offset applied; stored as polars Datetime(time_unit='us', time_zone='UTC') in time_utc",
    "schema": {
        "time_utc": "Datetime(us, UTC)",
        "open": "Float64",
        "high": "Float64",
        "low": "Float64",
        "close": "Float64",
        "tick_volume": "Int64",
        "spread": "Int64",
        "real_volume": "Int64",
    },
    "dedup_gap_treatment": "deduplicated on time_utc keep=first: 0 duplicates removed (101190 raw = 101190 kept). No gap filling, no bar synthesis, no volume imputation; bars as delivered by the server.",
    "rows": 101190,
    "bytes": 1667143,
    "sha256": "3e6ffab641ca23a455dd67d0d385aa35fc1e3d785b23a757adc23822210cc051",
    "golden_reference": {
        "path": "tests/golden/liquidity_70d_reference.json",
        "algorithm_version": "scalp_liquidity_v1.0.0",
        "schema_id": "scalp_liquidity_v1",
        "dimension": 60,
    },
    "parity_result": {
        "test": "tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity",
        "result": "1 passed",
        "exit_code": 0,
        "junit": "diagnostics/owner-m1-verification/liquidity-m1-golden.xml",
    },
    "notes": "Earlier attempts with Exness-MT5Trial9 XAUUSDm (72387 rows) and XAUUSD247m (108001 rows) failed parity. Authentic source identified from docs/architecture/database/DATA_GATE_REPORT.md (MetaQuotes-Demo, XAUUSD).",
}

out = Path("data/raw/XAUUSD_M1.provenance.json")
out.write_text(json.dumps(rec, indent=2), encoding="utf-8")
print("wrote", out)
