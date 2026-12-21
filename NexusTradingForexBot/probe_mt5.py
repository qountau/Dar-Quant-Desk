from datetime import UTC, datetime

import MetaTrader5 as mt5

PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"

if not mt5.initialize(path=PATH):
    print("initialize failed:", mt5.last_error())
    raise SystemExit(1)

print("version:", mt5.version())
print("terminal_info:", mt5.terminal_info().name if mt5.terminal_info() else None)
ai = mt5.account_info()
print("account:", ai.login if ai else None, "server:", ai.server if ai else None)

symbol = None
for cand in ("XAUUSDm", "XAUUSD"):
    info = mt5.symbol_info(cand)
    if info is None:
        mt5.symbol_select(cand, True)
        info = mt5.symbol_info(cand)
    if info is not None:
        symbol = cand
        print("using symbol:", cand, "visible:", info.visible, "digits:", info.digits)
        break

if symbol is None:
    print(
        "neither XAUUSDm nor XAUUSD found; symbols containing XAU:",
        [s.name for s in (mt5.symbols_get() or []) if "XAU" in s.name.upper()],
    )
    mt5.shutdown()
    raise SystemExit(1)

utc = UTC
start = datetime(2026, 5, 1, tzinfo=utc)
end = datetime(2026, 7, 15, tzinfo=utc)

rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, start, end)
if rates is None:
    print("copy_rates_range failed:", mt5.last_error())
else:
    print("bars:", len(rates))
    if len(rates):
        print("first:", datetime.fromtimestamp(int(rates[0]["time"]), tz=utc))
        print("last :", datetime.fromtimestamp(int(rates[-1]["time"]), tz=utc))
        print("columns:", rates.dtype.names)

mt5.shutdown()
