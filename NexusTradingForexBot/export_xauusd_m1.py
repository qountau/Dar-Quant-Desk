from datetime import datetime, timezone
from pathlib import Path

import MetaTrader5 as mt5
import polars as pl

TERMINAL = r"C:\Program Files\MetaTrader 5\terminal64.exe"
SYMBOL = "XAUUSD"
OUT = Path(r"D:\Dar-Quant-Desk\NexusTradingForexBot\data\raw\XAUUSD_M1.parquet")

UTC = timezone.utc
START = datetime(2026, 5, 1, tzinfo=UTC)
END = datetime(2026, 8, 18, tzinfo=UTC)

if not mt5.initialize(path=TERMINAL):
    raise SystemExit(f"initialize failed: {mt5.last_error()}")

try:
    info = mt5.symbol_info(SYMBOL)
    if info is None:
        mt5.symbol_select(SYMBOL, True)
        info = mt5.symbol_info(SYMBOL)
    if info is None:
        raise SystemExit(f"symbol {SYMBOL} unavailable")
    print("symbol:", info.name, "digits:", info.digits)

    rates = mt5.copy_rates_range(SYMBOL, mt5.TIMEFRAME_M1, START, END)
finally:
    mt5.shutdown()

if rates is None or len(rates) == 0:
    raise SystemExit("MT5 returned no rates")

times = [datetime.fromtimestamp(int(t), tz=UTC) for t in rates["time"]]

df = pl.DataFrame(
    {
        "time_utc": times,
        "open": [float(x) for x in rates["open"]],
        "high": [float(x) for x in rates["high"]],
        "low": [float(x) for x in rates["low"]],
        "close": [float(x) for x in rates["close"]],
        "tick_volume": [int(x) for x in rates["tick_volume"]],
        "spread": [int(x) for x in rates["spread"]],
        "real_volume": [int(x) for x in rates["real_volume"]],
    }
).sort("time_utc")

before = df.height
df = df.unique(subset=["time_utc"], keep="first", maintain_order=True)
after = df.height
print(f"rows raw={before} after_dedup={after} duplicates_removed={before-after}")

OUT.parent.mkdir(parents=True, exist_ok=True)
df.write_parquet(OUT)
print("wrote:", OUT)
print("first:", df["time_utc"][0])
print("last :", df["time_utc"][-1])
print("schema:", df.schema)