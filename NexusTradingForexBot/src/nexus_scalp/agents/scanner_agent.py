"""AGENT 1 — Market Scanner (multi-pair, adaptive).

Input : real MT5/paper bars + ticks per configured watchlist symbol.
Work  : ATR/volatility, momentum, tick activity, spread, session filter,
        liquidity proxy, and a composite rank. Runs across ALL watchlist
        pairs simultaneously (never single-pair).
Output: ranked opportunities persisted to tf_opportunities +
        GET /api/agents/scanner/opportunities.

Provenance: source is taken from the gateway (MT5_LIVE / MT5_DEMO /
PAPER_SIM) for tick fields and COMPUTED_FROM_BARS for derived metrics.
"""

from __future__ import annotations

from datetime import UTC
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import (
    SOURCE_COMPUTED_FROM_BARS,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)

#: SECTION 03 (E9): LABELLED FALLBACK ONLY — a static list is never the
#: universe authority (mandate §4). Used only when the broker catalogue is
#: unavailable; ``run()`` records which source the watchlist came from.
DEFAULT_WATCHLIST = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "XAUUSD"]


class MarketScannerAgent:
    name = "scanner"

    def __init__(self, gateway, store, watchlist: list[str] | None = None):
        self.gateway = gateway
        self.store = store
        if watchlist is not None:
            self.watchlist = list(watchlist)
            self.watchlist_source = "EXPLICIT"
        else:
            catalog: list[str] = []
            try:
                catalog = list(gateway.catalog_symbols() or [])
            except Exception:
                catalog = []
            self.watchlist = catalog or list(DEFAULT_WATCHLIST)
            self.watchlist_source = "BROKER_CATALOGUE" if catalog else "FALLBACK_STATIC"

    def run(self, timeframe: str = "M5", bars_count: int = 250) -> dict[str, Any]:
        st = self.gateway.status
        if not st.connected:
            return error_envelope(
                ErrorCodes.MT5_NOT_CONNECTED,
                f"scanner needs live bars: {st.detail}",
                extra={"watchlist": self.watchlist},
            )

        results: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        for sym in self.watchlist:
            try:
                row = self._scan_symbol(sym, timeframe, bars_count)
            except Exception as exc:
                errors.append({"symbol": sym, "error": str(exc)})
                continue
            if row is not None:
                results.append(row)

        if not results:
            return error_envelope(
                ErrorCodes.NO_DATA, f"no usable bars for any symbol; errors={errors}"
            )

        results.sort(key=lambda r: r["score"], reverse=True)
        for rank, row in enumerate(results, start=1):
            row["rank"] = rank
            self.store.execute(
                "INSERT INTO tf_opportunities(ts_utc, symbol, timeframe, rank, price,"
                " spread, atr_pips, momentum, volatility, tick_activity, session,"
                " score, metrics, source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    now_iso(),
                    row["symbol"],
                    row["timeframe"],
                    rank,
                    row["price"],
                    row["spread"],
                    row["atr_pips"],
                    row["momentum"],
                    row["volatility"],
                    row["tick_activity"],
                    row["session"],
                    row["score"],
                    _json(row["metrics"]),
                    row["source"],
                ),
            )
        self.store.event(
            self.name, "scan_all_pairs", "PASS", f"{len(results)} pairs ranked", {"errors": errors}
        )
        return envelope(
            {
                "opportunities": results,
                "watchlist": self.watchlist,
                "watchlist_source": self.watchlist_source,
                "scanned": len(results),
                "errors": errors,
            },
            source=st.source or SOURCE_COMPUTED_FROM_BARS,
            extra={"metrics_provenance": SOURCE_COMPUTED_FROM_BARS},
        )

    # ---- per-symbol work -------------------------------------------------
    def _scan_symbol(self, sym: str, timeframe: str, bars_count: int) -> dict[str, Any] | None:
        bars = self.gateway.bars(sym, timeframe=timeframe, count=bars_count)
        if len(bars) < 60:
            return None
        pip = ta.pip_size(sym)
        a = ta.atr(bars, 14)
        if not a or a <= 0:
            return None
        mom = ta.momentum_score(bars)
        if mom is None:
            return None
        act = ta.tick_activity(bars)
        vol_ratio = a / pip / 50.0  # normalised ATR in pips vs 50-pip baseline
        price = bars[-1]["c"]

        tick = self.gateway.tick(sym)
        spread = None
        if tick:
            bid, ask = tick.get("bid"), tick.get("ask")
            if bid and ask and ask >= bid:
                spread = round((ask - bid) / ta.display_pip(sym), 2)

        from datetime import datetime

        hour = datetime.now(UTC).hour
        sessions = ta.active_sessions(hour)
        session = "+".join(sessions) if sessions else "OFF_SESSION"

        # composite score: momentum strength + volatility fit + activity boost
        score = abs(mom) * 60.0 + min(25.0, vol_ratio * 15.0)
        if act is not None:
            score += min(15.0, (act - 1.0) * 25.0 if act > 1 else 0.0)
        if not sessions:
            score *= 0.7  # session filter penalty (adaptive, documented)

        return {
            "symbol": sym,
            "timeframe": timeframe,
            "ts_utc": now_iso(),
            "price": price,
            "spread": spread,
            "atr_pips": round(a / pip, 1),
            "momentum": round(mom, 3),
            "volatility": round(vol_ratio, 3),
            "tick_activity": act,
            "session": session,
            "score": round(score, 2),
            "direction": "BUY" if mom > 0 else "SELL",
            "source": self.gateway.status.source,
            "metrics": {
                "atr_raw": a,
                "pip": pip,
                "bars": len(bars),
                "last_bar_utc": bars[-1]["t"],
                "sessions_active": sessions,
            },
        }


def _json(obj: Any) -> str:
    import json

    return json.dumps(obj, default=str)
