"""Multi-instrument live scanner (owner mission §4) — REAL broker catalogue.

Discovers the broker's actual instrument catalogue through the MT5 adapter
(raw symbols_get rows + per-symbol specs), keeps an isolated, bounded state
record per broker instrument (original broker symbol preserved; similar names
are NEVER merged — each broker symbol is its own contract record), and runs
bounded-concurrency scan cycles that refresh ticks/spreads/freshness and mark
stale instruments. Eligible instruments are what the runtime should monitor;
governed union into execution.enabled_symbols is the caller's audited action.

Metrics (mission §7): scan cycle duration, per-symbol processing ms, queue
depth, stale/dropped counts — all returned from scan_cycle(), never invented.

Everything here is deterministic and free of broker I/O beyond the adapter
interface; tests use labeled fixtures that are never presented as broker data.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


def _display_pip(symbol: str) -> float:
    s = (symbol or "").upper()
    if "JPY" in s:
        return 0.01
    if "XAU" in s or "GOLD" in s:
        return 0.01
    return 0.0001


@dataclass
class InstrumentState:
    """Isolated per-instrument processing state (one record per BROKER symbol)."""

    broker_symbol: str
    canonical: str
    specs: dict[str, Any] = field(default_factory=dict)
    aliases: set[str] = field(default_factory=set)
    last_tick: dict[str, Any] | None = None
    bars: deque = field(default_factory=lambda: deque(maxlen=512))
    signal_history: deque = field(default_factory=lambda: deque(maxlen=256))
    freshness_ts: float = 0.0
    regime: str = "UNKNOWN"
    eligible: bool = False
    ineligible_reason: str = ""
    execution_ready: bool = False
    scan_latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "broker_symbol": self.broker_symbol,
            "canonical": self.canonical,
            "specs": self.specs,
            "aliases": sorted(self.aliases),
            "last_tick": self.last_tick,
            "bars": len(self.bars),
            "signal_history": len(self.signal_history),
            "freshness_ts": self.freshness_ts,
            "regime": self.regime,
            "eligible": self.eligible,
            "ineligible_reason": self.ineligible_reason,
            "execution_ready": self.execution_ready,
            "scan_latency_ms": self.scan_latency_ms,
        }


class MultiInstrumentScanner:
    """Broker-catalogue scanner with bounded concurrency and bounded state."""

    def __init__(
        self,
        adapter: Any,
        *,
        max_instruments: int = 64,
        concurrency: int = 8,
        spread_caps: dict[str, float] | None = None,
        stale_after_sec: float = 5.0,
        allowlist: list[str] | None = None,
    ):
        self.adapter = adapter
        self.max_instruments = max_instruments
        self.concurrency = max(1, int(concurrency))
        self.spread_caps = spread_caps or {"XAU": 25.0, "FX": 8.0}
        self.stale_after_sec = stale_after_sec
        self.registry: dict[str, InstrumentState] = {}
        self._alias_index: dict[str, str] = {}  # alias/canonical -> broker_symbol (no merging)
        self._sem = asyncio.Semaphore(self.concurrency)
        #: Owner-approved instrument allowlist (broker spellings). When set,
        #: discovery probes ONLY these — never the broker's full catalogue.
        self.allowlist: list[str] | None = list(allowlist) if allowlist else None

    # ---- discovery (mission §4: broker catalogue, specs, aliases) ----------
    def _raw_symbols(self) -> list[Any]:
        for name in ("_list_broker_symbols", "get_broker_symbols", "list_broker_symbols"):
            fn = getattr(self.adapter, name, None)
            if callable(fn):
                try:
                    return list(fn() or [])
                except Exception:
                    return []
        return []

    @staticmethod
    def _row_name(row: Any) -> str | None:
        if isinstance(row, str):
            return row.strip() or None
        name = getattr(row, "name", None)
        return name.strip() if isinstance(name, str) and name.strip() else None

    def discover(self) -> dict[str, Any]:
        if self.allowlist:
            # Owner-approved universe ONLY (owner order 2026-12-21): never
            # enumerate the broker catalogue, never probe non-approved names.
            rows = list(self.allowlist)
        else:
            rows = self._raw_symbols()
        added, ineligible = 0, {}
        for row in rows[: self.max_instruments]:
            name = self._row_name(row)
            if not name:
                continue
            if name not in self.registry:
                self.registry[name] = InstrumentState(broker_symbol=name, canonical=name)
                added += 1
            st = self.registry[name]
            # canonical identity via the adapter resolver when available; the
            # broker symbol itself remains the primary key (never merged).
            resolver = getattr(self.adapter, "resolve_symbol", None) or getattr(
                self.adapter, "_resolved_symbol", None
            )
            if callable(resolver):
                try:
                    resolved = resolver(name)
                    if isinstance(resolved, str) and resolved:
                        st.canonical = resolved
                except Exception:
                    pass
            st.aliases.add(name)
            if st.canonical != name:
                st.aliases.add(st.canonical)
            self._alias_index[name.upper()] = name
            self._alias_index[st.canonical.upper()] = name
            specs_fn = getattr(self.adapter, "get_symbol_info", None)
            if callable(specs_fn):
                try:
                    info = specs_fn(name)
                    st.specs = _specs_dict(info)
                except Exception:
                    st.specs = {}
            st.eligible, st.ineligible_reason = self._structural_eligibility(st)
            if not st.eligible and self.allowlist and name in self.allowlist:
                # Owner-approved instruments are ALWAYS eligible: spec probing
                # (get_symbol_info) is enrichment only — the tick feed is the
                # real gate. Thin specs / probing failures never drop a pair
                # the owner ordered (NO_SPECS, BAD_CONTRACT_SIZE, ... alike).
                st.eligible, st.ineligible_reason = (
                    True,
                    f"specs_probe:{st.ineligible_reason or 'thin'}",
                )
            if not st.eligible:
                ineligible[name] = st.ineligible_reason
        catalog_hash = hashlib.sha256("|".join(sorted(self.registry)).encode()).hexdigest()[:16]
        return {
            "discovered": len(self.registry),
            "new": added,
            "eligible": sum(1 for st in self.registry.values() if st.eligible),
            "ineligible": ineligible,
            "catalog_hash": catalog_hash,
        }

    def _structural_eligibility(self, st: InstrumentState) -> tuple[bool, str]:
        sp = st.specs or {}
        if not sp:
            return False, "NO_SPECS"
        if sp.get("trade_mode") is not None and not sp.get("trade_mode_ok", True):
            return False, "TRADE_DISABLED"
        if float(sp.get("contract_size") or 0) <= 0:
            return False, "BAD_CONTRACT_SIZE"
        if int(sp.get("digits") or 0) <= 0:
            return False, "BAD_DIGITS"
        return True, ""

    # ---- scan cycle (bounded concurrency; metrics; staleness) -------------
    async def scan_cycle(self, tick_fetcher: Callable[[str], Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        # scan every STRUCTURALLY eligible instrument (even never-ticked ones);
        # eligible_symbols() below is the stricter "fresh + monitorable" view.
        symbols = [s for s, st in self.registry.items() if st.eligible]
        queue_depth = len(symbols)
        results = await asyncio.gather(*(self._refresh_one(sym, tick_fetcher) for sym in symbols))
        stale = [s for s, ok in zip(symbols, results, strict=False) if not ok]
        dropped = sum(1 for s in symbols if self.registry[s].last_tick is None)
        cycle_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "cycle_ms": round(cycle_ms, 2),
            "queue_depth": queue_depth,
            "stale": stale,
            "dropped": dropped,
            "per_symbol_ms": {s: round(self.registry[s].scan_latency_ms, 2) for s in symbols},
        }

    async def _refresh_one(self, symbol: str, tick_fetcher: Callable[[str], Any]) -> bool:
        async with self._sem:
            t0 = time.perf_counter()
            try:
                tick = (
                    await tick_fetcher(symbol)
                    if asyncio.iscoroutinefunction(tick_fetcher)
                    else tick_fetcher(symbol)
                )
            except Exception:
                tick = None
            st = self.registry[symbol]
            st.scan_latency_ms = (time.perf_counter() - t0) * 1000.0
            if tick is None:
                return False
            bid = _f(getattr(tick, "bid", None) if not isinstance(tick, dict) else tick.get("bid"))
            ask = _f(getattr(tick, "ask", None) if not isinstance(tick, dict) else tick.get("ask"))
            if bid is None or ask is None:
                return False
            ts = (
                _f(
                    getattr(tick, "timestamp", None)
                    if not isinstance(tick, dict)
                    else tick.get("timestamp")
                )
                or time.time()
            )
            st.last_tick = {"bid": bid, "ask": ask, "ts": ts}
            st.freshness_ts = time.time()
            spread = (ask - bid) / _display_pip(symbol)
            st.execution_ready = spread <= self.spread_caps.get(
                "XAU" if ("XAU" in symbol.upper() or "GOLD" in symbol.upper()) else "FX",
                float("inf"),
            )
            return True

    # ---- accessors ---------------------------------------------------------
    def eligible_symbols(self) -> list[str]:
        return [
            s
            for s, st in self.registry.items()
            if st.eligible
            and st.last_tick is not None
            and (time.time() - st.freshness_ts) <= self.stale_after_sec
        ]

    def instrument_context(self, symbol: str) -> dict[str, Any] | None:
        st = self.registry.get(symbol) or self.registry.get(
            self._alias_index.get(symbol.upper(), ""), None
        )
        return st.to_dict() if st else None

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(
                {"version": 1, "registry": {k: v.to_dict() for k, v in self.registry.items()}}, fh
            )

    def load(self, path: str) -> int:
        try:
            doc = json.load(open(path, encoding="utf-8"))
        except Exception:
            return 0
        n = 0
        for k, d in (doc.get("registry") or {}).items():
            if k not in self.registry:
                self.registry[k] = InstrumentState(broker_symbol=k, canonical=d.get("canonical", k))
                self.registry[k].specs = d.get("specs") or {}
                self.registry[k].eligible = bool(d.get("eligible"))
                self.registry[k].ineligible_reason = d.get("ineligible_reason", "")
                n += 1
        return n


def _specs_dict(info: Any) -> dict[str, Any]:
    if info is None:
        return {}
    if isinstance(info, dict):
        d = info
    else:
        d = {
            k: getattr(info, k)
            for k in (
                "digits",
                "contract_size",
                "tick_size",
                "tick_value",
                "volume_min",
                "volume_step",
                "volume_max",
                "trade_mode",
                "point",
            )
            if hasattr(info, k)
        }
    out = dict(d)
    if "trade_mode" in out and "trade_mode_ok" not in out:
        try:
            out["trade_mode_ok"] = int(out["trade_mode"]) in (0, 4) or bool(out["trade_mode"])
        except Exception:
            out["trade_mode_ok"] = True
    return out


def _f(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
