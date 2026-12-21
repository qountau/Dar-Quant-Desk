"""MT5 → dashboard live feed writer (run on the OWNER'S Windows machine).

Publishes `live_market.json` next to the prototype's data/ folder (or a served
directory) every few seconds. The desk panels poll this file and flip from
SNAPSHOT mode to LIVE mode the instant fresh data appears, recomputing spreads,
regimes, sizing and queue state from real market info.

Modes
-----
normal      : reads REAL MT5 ticks/bars      → data_class = "LIVE_MT5_FEED"
--self-test : pipeline verification WITHOUT a terminal. Writes values derived
              from the project's real candle snapshot and labels them
              data_class = "SELF_TEST_FEED" — panels show a loud SELF-TEST badge.
              NEVER presented as live market data.

NO orders, NO modifications — tick/bar reads only (same read-only contract as
the commissioning session).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

WATCH = [
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "USDCHF",
    "AUDUSD",
    "USDCAD",
    "NZDUSD",
    "GBPJPY",
    "EURJPY",
    "XAUUSD",
]

OUT_SCHEMA = "live-market-feed-1.0.0"


def self_test_feed(out: Path) -> dict:
    src = Path(__file__).resolve().parents[1] / "public" / "data" / "real_candles.json"
    snap = json.loads(src.read_text()) if src.exists() else {}
    symbols = {}
    for w in WATCH:
        key = f"{w}_M5"
        rows = snap.get(key)
        if not rows:
            continue
        closes = [r[4] for r in rows[-200:]]
        px = closes[-1]
        pip = 0.001 if "JPY" in w else 0.01 if w.startswith("XAU") else 0.00001
        spread = {"EURUSD": 0.2, "GBPUSD": 0.4, "XAUUSD": 2.0}.get(w, 0.8)  # ASSUMPTION grid values
        symbols[w] = {
            "bid": round(px - spread * pip / 2, 6),
            "ask": round(px + spread * pip / 2, 6),
            "spread_pips": spread,
            "point": pip,
            "closes_recent": closes[-80:],
            "note": "self-test values derived from real snapshot — NOT live market",
        }
    payload = {
        "schema": OUT_SCHEMA,
        "data_class": "SELF_TEST_FEED",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "self-test writer (pipeline verification only)",
        "symbols": symbols,
    }
    out.write_text(json.dumps(payload))
    return payload


def live_feed(out: Path) -> dict:
    import MetaTrader5 as mt5  # type: ignore

    if not mt5.initialize():
        raise RuntimeError(f"mt5.initialize() failed: {mt5.last_error()}")
    symbols = {}
    for w in WATCH:
        info = mt5.symbol_info(w)
        if info is None:
            continue
        t = mt5.symbol_info_tick(w)
        if t is None:
            continue
        rates = mt5.copy_rates_from_pos(w, mt5.TIMEFRAME_M5, 0, 200)
        closes = [float(r["close"]) for r in rates] if rates is not None else []
        (t.ask - t.bid) / info.point * (info.trade_tick_size or info.point) / (info.point or 1e-9)
        symbols[w] = {
            "bid": t.bid,
            "ask": t.ask,
            "spread_pips": round(
                (t.ask - t.bid) / (info.point or 1e-9) / (10 if info.digits == 5 else 1), 2
            ),
            "point": info.point,
            "digits": info.digits,
            "time": t.time,
            "closes_recent": closes[-80:],
        }
    payload = {
        "schema": OUT_SCHEMA,
        "data_class": "LIVE_MT5_FEED",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": f"MetaTrader5 terminal · account {getattr(mt5.account_info(), 'login', '?')}",
        "symbols": symbols,
    }
    mt5.shutdown()
    out.write_text(json.dumps(payload))
    # append spread history for the histogram panel (rolling evidence file)
    hist = out.parent / "live_spread_history.jsonl"
    with hist.open("a") as fh:
        for w, v in symbols.items():
            fh.write(
                json.dumps(
                    {"ts": payload["generated_utc"], "symbol": w, "spread_pips": v["spread_pips"]}
                )
                + "\n"
            )
    return payload


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="public/data/live_market.json")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            p = self_test_feed(out) if args.self_test else live_feed(out)
            print(f"wrote {out} ({p['data_class']}) symbols={len(p['symbols'])}")
        except Exception as e:
            print(f"feed error (honest): {e!r} — panels stay in SNAPSHOT/STALE mode")
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
