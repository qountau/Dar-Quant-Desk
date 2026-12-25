"""MT5 / paper data gateway for the trading-floor agents.

Wraps the engine's real adapters (DirectMT5Adapter / PaperMT5Adapter) behind a
single facade with HONEST degradation:

* Windows + MetaTrader5 + terminal reachable  -> source MT5_LIVE / MT5_DEMO
* paper mode explicitly selected               -> source PAPER_SIM
* anything missing                             -> MT5_NOT_CONNECTED structured error

No synthetic prices are ever produced here. On non-Windows dev machines the
native package is absent by design (requirements pin it to win32) and the
gateway reports MT5_NOT_CONNECTED — exactly as the mission requires.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any

from nexus_scalp.agents.contracts import (
    SOURCE_MT5_DEMO,
    SOURCE_MT5_LIVE,
    SOURCE_PAPER_SIM,
    ErrorCodes,
    error_envelope,
)


@dataclass
class GatewayStatus:
    connected: bool
    mode: str  # MT5 | PAPER | OFFLINE
    source: str | None  # provenance label when connected
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "connected": self.connected,
            "mode": self.mode,
            "source": self.source,
            "detail": self.detail,
        }


class TradingFloorGateway:
    """Connection facade. select paper via NEXUS_TF_MODE=paper (explicit only)."""

    def __init__(self, store: Any = None):
        self._store = store
        self._adapter: Any = None
        self._status = GatewayStatus(False, "OFFLINE", None, "not initialised")
        self._boot()

    # ---- boot ------------------------------------------------------------
    def _boot(self) -> None:
        mode = os.environ.get("NEXUS_TF_MODE", "mt5").strip().lower()
        if mode == "paper":
            self._boot_paper()
        else:
            self._boot_mt5()

    def _boot_mt5(self) -> None:
        if sys.platform != "win32":
            self._status = GatewayStatus(
                False, "OFFLINE", None, "MetaTrader5 requires Windows (sys.platform != win32)"
            )
            return
        try:
            from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
        except Exception as exc:  # pragma: no cover - import guard
            self._status = GatewayStatus(False, "OFFLINE", None, f"adapter import: {exc}")
            return
        try:
            adapter = DirectMT5Adapter()
            ok = adapter.connect()
            if not ok:
                self._status = GatewayStatus(
                    False, "OFFLINE", None, "DirectMT5Adapter.connect() returned False"
                )
                return
            self._adapter = adapter
            account_type = self._safe_account_type(adapter)
            source = SOURCE_MT5_DEMO if account_type == "demo" else SOURCE_MT5_LIVE
            self._status = GatewayStatus(True, "MT5", source, f"connected ({account_type})")
        except Exception as exc:  # pragma: no cover - terminal side
            self._status = GatewayStatus(False, "OFFLINE", None, f"connect failed: {exc}")

    def _boot_paper(self) -> None:
        try:
            from nexus_scalp.adapters.paper.paper_data import build_paper_adapter
            from nexus_scalp.configuration.config import AppConfig

            try:
                _symbol = str(AppConfig().execution.enabled_symbols[0])
            except Exception:
                _symbol = "XAUUSD"
            adapter = build_paper_adapter(symbol=_symbol)
            if hasattr(adapter, "connect"):
                adapter.connect()
            self._adapter = adapter
            self._status = GatewayStatus(
                True, "PAPER", SOURCE_PAPER_SIM, "paper adapter (explicit NEXUS_TF_MODE=paper)"
            )
        except Exception as exc:
            self._status = GatewayStatus(False, "OFFLINE", None, f"paper boot failed: {exc}")

    @staticmethod
    def _safe_account_type(adapter: Any) -> str:
        try:
            info = adapter.get_account_info()
            val = getattr(info, "account_type", None) or getattr(info, "trade_mode", None)
            if val is None and isinstance(info, dict):
                val = info.get("trade_mode")
            return str(val).lower() if val is not None else "unknown"
        except Exception:
            return "unknown"

    # ---- public API ------------------------------------------------------
    @property
    def status(self) -> GatewayStatus:
        # re-verify liveness cheaply
        if self._adapter is not None and hasattr(self._adapter, "is_connected"):
            try:
                live = bool(self._adapter.is_connected())
                if not live:
                    self._status = GatewayStatus(
                        False, "OFFLINE", None, "adapter reports disconnected"
                    )
            except Exception as exc:
                self._status = GatewayStatus(False, "OFFLINE", None, f"is_connected: {exc}")
        return self._status

    def require(self) -> tuple[Any | None, dict | None]:
        """(adapter, None) when connected, else (None, structured error)."""
        st = self.status
        if self._adapter is None or not st.connected:
            return None, error_envelope(
                ErrorCodes.MT5_NOT_CONNECTED,
                st.detail or "no MT5/paper connection",
                source=None,
                extra={"status": st.as_dict()},
            )
        return self._adapter, None

    def catalog_symbols(self) -> list[str]:
        """Broker catalogue names via the port contract (SECTION 03, E9).

        Returns [] when no catalogue is available — the caller must then use
        a LABELLED fallback list, never present it as discovered.
        """
        adapter = self._adapter
        if adapter is None:
            return []
        try:
            from nexus_scalp.adapters.mt5.providers import symbol_row_name

            rows = adapter.get_symbol_catalog()
            return [n for n in (symbol_row_name(r) for r in (rows or [])) if n]
        except Exception:
            return []

    def bars(self, symbol: str, timeframe: str = "M5", count: int = 250) -> list[dict[str, Any]]:
        """Real bars from the adapter as plain dicts. [] when unavailable."""
        adapter, err = self.require()
        if err:
            return []
        out: list[dict[str, Any]] = []
        try:
            raw = adapter.get_rate_history(symbol, timeframe=timeframe, count=count)
        except Exception:
            return []
        for b in raw or []:
            row = _bar_to_dict(b)
            if row:
                out.append(row)
        return out

    def account_snapshot(self) -> dict[str, Any] | None:
        adapter, err = self.require()
        if err:
            return None
        try:
            snap = adapter.get_account_snapshot()
        except Exception:
            return None
        return _dataclass_to_dict(snap)

    def positions(self) -> list[dict[str, Any]]:
        adapter, err = self.require()
        if err:
            return []
        try:
            rows = adapter.get_all_positions()
        except Exception:
            return []
        return [_dataclass_to_dict(p) for p in (rows or [])]

    def tick(self, symbol: str) -> dict[str, Any] | None:
        adapter, err = self.require()
        if err:
            return None
        try:
            t = adapter.get_last_tick(symbol)
        except Exception:
            return None
        return _dataclass_to_dict(t)


# ---- normalisers ----------------------------------------------------------
def _dataclass_to_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    out = {}
    for key in dir(obj):
        if key.startswith("_"):
            continue
        try:
            val = getattr(obj, key)
        except Exception:
            continue
        if callable(val):
            continue
        out[key] = val
    return out


def _bar_to_dict(b: Any) -> dict[str, Any] | None:
    d = _dataclass_to_dict(b)

    def pick(*names):
        for n in names:
            if n in d and d[n] is not None:
                return d[n]
        return None

    ts = pick("time", "t", "ts", "timestamp")
    o = pick("open", "o")
    h = pick("high", "h")
    l = pick("low", "l")
    c = pick("close", "c")
    if None in (ts, o, h, l, c):
        return None
    vol = pick("volume", "tick_volume", "real_volume", "v")
    return {
        "t": ts,
        "o": float(o),
        "h": float(h),
        "l": float(l),
        "c": float(c),
        "v": float(vol) if vol is not None else 0.0,
    }
