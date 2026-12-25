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
import logging
import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# SECTION 03 (mandate §4): explicit per-instrument lifecycle states.
# ---------------------------------------------------------------------------
# One state per broker instrument, with a precise reason. States are recorded
# from actual runtime events only — never inferred, never fabricated.
class InstrumentStateName:
    DISCOVERED = "DISCOVERED"  # present in the broker catalogue
    DATA_AVAILABLE = "DATA_AVAILABLE"  # fresh tick received at least once
    SCANNING = "SCANNING"  # currently inside a scan pass (transient)
    ANALYSIS_READY = "ANALYSIS_READY"  # specs ok + fresh data -> scan/analyse
    OPPORTUNITY_DETECTED = "OPPORTUNITY_DETECTED"  # pipeline flagged a setup
    SIGNAL_GENERATED = "SIGNAL_GENERATED"  # pipeline raised a signal
    TEMPORARILY_UNAVAILABLE = "TEMPORARILY_UNAVAILABLE"  # fetch failed/stale
    BROKER_RESTRICTED = "BROKER_RESTRICTED"  # broker/account restriction
    INSTRUMENT_DISABLED = "INSTRUMENT_DISABLED"  # trade_mode == DISABLED
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"  # missing/invalid contract specs
    REJECTED_WITH_REASON = "REJECTED_WITH_REASON"  # gates said no (reason kept)
    RETIRED = "RETIRED"  # broker catalogue no longer lists the instrument


ALL_INSTRUMENT_STATES: frozenset[str] = frozenset(
    {
        InstrumentStateName.DISCOVERED,
        InstrumentStateName.DATA_AVAILABLE,
        InstrumentStateName.SCANNING,
        InstrumentStateName.ANALYSIS_READY,
        InstrumentStateName.OPPORTUNITY_DETECTED,
        InstrumentStateName.SIGNAL_GENERATED,
        InstrumentStateName.TEMPORARILY_UNAVAILABLE,
        InstrumentStateName.BROKER_RESTRICTED,
        InstrumentStateName.INSTRUMENT_DISABLED,
        InstrumentStateName.INSUFFICIENT_DATA,
        InstrumentStateName.REJECTED_WITH_REASON,
        InstrumentStateName.RETIRED,
    }
)

#: Section 03 (E3): per-class display-pip scales for the spread gate. The
#: class of an instrument is derived from its broker name + specs — an
#: unclassifiable instrument is LABELLED and never gated by a wrong-class cap.
_CLASS_PIP: dict[str, float] = {
    "FX": 0.0001,
    "FX_JPY": 0.01,
    "XAU": 0.01,
    "METAL": 0.01,
    "INDEX": 1.0,
    "ENERGY": 0.01,
    "CRYPTO": 1.0,
}

_INDEX_HINTS = (
    "US30",
    "US500",
    "US100",
    "NAS",
    "SPX",
    "DAX",
    "GER40",
    "FTSE",
    "UK100",
    "JP225",
    "AUS200",
    "EU50",
    "HK50",
    "STOXX",
    "NIKKEI",
)
_ENERGY_HINTS = ("OIL", "WTI", "BRENT", "NATGAS", "GAS", "XBR", "XTI")
_CRYPTO_HINTS = ("BTC", "ETH", "LTC", "XRP", "SOL", "DOGE", "ADA", "BNB")
_METAL_HINTS = ("XAU", "XAG", "XPT", "XPD", "GOLD", "SILVER", "PLATIN", "PALLAD")


def instrument_class(symbol: str, specs: dict[str, Any] | None = None) -> str:
    """Classify a broker instrument for gate/report purposes (E3).

    Name hints first; contract-size heuristics as a fallback. Returns
    ``"OTHER"`` for anything unclassifiable — the caller must LABEL it and
    must NOT apply a wrong-class gate to it.
    """
    s = (symbol or "").upper()
    if any(h in s for h in _METAL_HINTS):
        return "XAU" if ("XAU" in s or "GOLD" in s) else "METAL"
    if any(h in s for h in _INDEX_HINTS):
        return "INDEX"
    if any(h in s for h in _ENERGY_HINTS):
        return "ENERGY"
    if any(h in s for h in _CRYPTO_HINTS):
        return "CRYPTO"
    if "JPY" in s:
        return "FX_JPY"
    # FX heuristic: 6-8 pure-alpha letters (EURUSD, USDCHF, EURUSDM, ...).
    core = "".join(ch for ch in s if ch.isalpha())
    if 6 <= len(core) <= 8 and core.isalpha():
        return "FX"
    return "OTHER"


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
    #: SECTION 03 (E2, mandate §4): explicit lifecycle state + precise reason.
    state: str = "DISCOVERED"
    state_reason: str = "CATALOGUE_DISCOVERED"
    state_ts: float = 0.0
    #: Gate/report metadata (E3): instrument class + spread-gate verdict.
    instrument_class: str = "OTHER"
    spread_gate: str = ""  # PASS | FAIL | SKIPPED_NO_CAP | SKIPPED_NO_CLASS
    #: Last fetch failure (isolated per instrument — one bad symbol never
    #: hides WHY another one is fine).
    last_fetch_error: str = ""
    #: SECTION 13 (S13-1): optional transition journal hook (set by the
    #: scanner; excluded from serialization). Every audited transition is
    #: durably recorded through it — failure-isolated by the hook itself.
    on_transition: Any = None

    def set_state(self, state: str, reason: str = "") -> None:
        """Audited state transition (never fabricates; unknown states rejected)."""
        if state not in ALL_INSTRUMENT_STATES:
            raise ValueError(f"unknown instrument state: {state!r}")
        old_state = self.state
        self.state = state
        self.state_reason = reason
        self.state_ts = time.time()
        hook = self.on_transition
        if hook is not None:
            try:
                hook(self.broker_symbol, old_state, state, reason)
            except Exception:
                pass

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
            "state": self.state,
            "state_reason": self.state_reason,
            "state_ts": self.state_ts,
            "instrument_class": self.instrument_class,
            "spread_gate": self.spread_gate,
            "last_fetch_error": self.last_fetch_error,
        }


class MultiInstrumentScanner:
    """Broker-catalogue scanner with bounded concurrency and bounded state."""

    def __init__(
        self,
        adapter: Any,
        *,
        # S15-2: documented mandate default is 512 (scanner_integration.py
        # build_scanner: "the hard cap is multi_symbol.max_instruments
        # (configurable, default 512)"). The historical class default of 64
        # silently truncated any DIRECTLY-constructed scanner's universe —
        # a static-list-style cap the mandate forbids. Aligned to 512.
        max_instruments: int = 512,
        concurrency: int = 8,
        spread_caps: dict[str, float] | None = None,
        stale_after_sec: float = 5.0,
        allowlist: list[str] | None = None,
        journal_path: str | None = None,
    ):
        self.adapter = adapter
        self.max_instruments = max_instruments
        self.concurrency = max(1, int(concurrency))
        self.spread_caps = spread_caps or {"XAU": 25.0, "FX": 8.0}
        self.stale_after_sec = stale_after_sec
        self.registry: dict[str, InstrumentState] = {}
        self._alias_index: dict[str, str] = {}  # alias/canonical -> broker_symbol (no merging)
        self._sem = asyncio.Semaphore(self.concurrency)
        #: SECTION 1 (mandate D): EXPLICIT OPERATOR SCOPE (broker spellings).
        #: Empty/None = no restriction (the default) — the broker catalogue is
        #: the universe. Non-empty = a LOUD restriction applied in discovery.
        self.allowlist: list[str] | None = list(allowlist) if allowlist else None
        #: SECTION 13 (S13-1): durable append-only catalogue history journal.
        #: Path: env NEXUS_SCANNER_HISTORY or artifacts/scanner_catalogue_history.jsonl;
        #: journal_path=None disables (explicitly, for isolated fixtures).
        if journal_path is None:
            import os as _os

            _jp = _os.environ.get("NEXUS_SCANNER_HISTORY", "artifacts/scanner_catalogue_history.jsonl")
        else:
            _jp = str(journal_path)
        self.history_journal_path: str | None = _jp or None

    # ---- discovery (mission §4: broker catalogue, specs, aliases) ----------
    def _raw_symbols(self) -> list[Any]:
        for name in (
            "get_symbol_catalog",
            "_list_broker_symbols",
            "get_broker_symbols",
            "list_broker_symbols",
        ):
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
        if isinstance(row, dict):
            # SECTION 02 (D3): port-contract catalogue rows may be plain
            # dicts (remote/MCP/paper transports).
            for key in ("name", "symbol"):
                value = row.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            return None
        name = getattr(row, "name", None)
        return name.strip() if isinstance(name, str) and name.strip() else None

    def discover(self) -> dict[str, Any]:
        """Discover the active universe from the BROKER CATALOGUE.

        SECTION 1 (2026-12-22, master mandate D): discovery always
        enumerates the broker catalogue. ``allowlist`` is an EXPLICIT
        OPERATOR SCOPE (empty/None = no restriction, the default): an
        out-of-scope instrument is excluded LOUDLY with reason
        ``OPERATOR_RESTRICTED`` + a WARN event — a static list never
        silently overrides the catalogue. Structural gates stay the
        legitimate safety/broker restrictions (TRADE_DISABLED,
        BAD_CONTRACT_SIZE, BAD_DIGITS always exclude); NO_SPECS on an
        explicitly scoped instrument may be a live probe failure and is
        kept with an audited ``specs_probe:`` label, never silently
        dropped.
        """
        from nexus_scalp.application.live.feature_contract import symbols_match

        log = logging.getLogger("nexus_scalp.application.live.multi_scanner")
        rows = self._raw_symbols()
        scope: list[str] | None = list(self.allowlist) if self.allowlist else None
        added, ineligible = 0, {}
        restricted = 0
        probe_failures: list[str] = []
        seen: set[str] = set()
        for row in rows:
            name = self._row_name(row)
            if not name:
                continue
            seen.add(name)
        for row in rows[: self.max_instruments]:
            name = self._row_name(row)
            if not name:
                continue
            if name not in self.registry:
                self.registry[name] = self._attach_hook(
                    InstrumentState(broker_symbol=name, canonical=name)
                )
                self.registry[name].set_state(
                    InstrumentStateName.DISCOVERED, "CATALOGUE_DISCOVERED"
                )
                added += 1
            st = self.registry[name]
            if st.state == InstrumentStateName.RETIRED:
                # A previously retired instrument re-appeared in the catalogue.
                st.set_state(InstrumentStateName.DISCOVERED, "CATALOGUE_REAPPEARED")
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
            st.instrument_class = instrument_class(name, st.specs)
            st.eligible, st.ineligible_reason = self._structural_eligibility(st)
            in_scope = scope is None or any(
                symbols_match(name, s) or symbols_match(st.canonical, s) for s in scope
            )
            if scope is not None and not in_scope:
                # LOUD operator scope — recorded + WARN, never silent.
                st.eligible, st.ineligible_reason = False, "OPERATOR_RESTRICTED"
                st.set_state(InstrumentStateName.REJECTED_WITH_REASON, "OPERATOR_RESTRICTED")
                restricted += 1
                log.warning(
                    "scanner.universe.restricted symbol=%s scope_source=execution.enabled_symbols",
                    name,
                )
            elif (
                not st.eligible
                and scope is not None
                and in_scope
                and st.ineligible_reason == "NO_SPECS"
            ):
                # Explicitly scoped + the probe failed — the tick feed is the
                # real gate; never silently drop a pair the operator scoped.
                # Unscoped catalogue entries keep NO_SPECS as a structural
                # gate (the strict "structurally eligible" universe).
                probe_failures.append(f"{name}:{st.ineligible_reason}")
                st.eligible, st.ineligible_reason = True, f"specs_probe:{st.ineligible_reason}"
                st.set_state(InstrumentStateName.DISCOVERED, f"specs_probe:{st.ineligible_reason}")
            elif not st.eligible:
                # SECTION 03 (E2): precise blocked state per structural reason.
                reason = st.ineligible_reason
                if reason == "TRADE_DISABLED":
                    st.set_state(InstrumentStateName.INSTRUMENT_DISABLED, reason)
                elif reason == "BROKER_RESTRICTED":
                    st.set_state(InstrumentStateName.BROKER_RESTRICTED, reason)
                else:
                    st.set_state(InstrumentStateName.INSUFFICIENT_DATA, reason)
            if not st.eligible:
                ineligible[name] = st.ineligible_reason
        # SECTION 03 (E1): RETIRE instruments the broker no longer lists.
        # Retirement only considers the FULL catalogue (never the
        # max_instruments cap): a symbol beyond the admission cap is merely
        # uncatalogued, not gone.
        retired = 0
        for name, st in list(self.registry.items()):
            if name in seen or st.state == InstrumentStateName.RETIRED:
                continue
            st.eligible = False
            st.ineligible_reason = "CATALOGUE_REMOVED"
            st.set_state(InstrumentStateName.RETIRED, "CATALOGUE_REMOVED")
            retired += 1
            log.warning("scanner.universe.retired symbol=%s reason=CATALOGUE_REMOVED", name)
        catalog_hash = hashlib.sha256("|".join(sorted(self.registry)).encode()).hexdigest()[:16]
        states_histogram: dict[str, int] = {}
        for st in self.registry.values():
            states_histogram[st.state] = states_histogram.get(st.state, 0) + 1
        summary = {
            "eligible_count": sum(
                1 for st in self.registry.values() if st.eligible
            ),
            "candidates_count": len(rows),
            "restricted_count": restricted,
            "retired_count": retired,
            "scope_active": bool(scope),
            "states": states_histogram,
        }
        if probe_failures:
            log.warning("scanner.discovery.probe_failures events=%s", probe_failures)
        log.info("scanner.discovery.summary %s", summary)
        return {
            "discovered": len(self.registry),
            "new": added,
            "retired": retired,
            "eligible": summary["eligible_count"],
            "ineligible": ineligible,
            "catalog_hash": catalog_hash,
            "catalog_changed": bool(added or retired),
            "probe_failure_events": probe_failures,
            "summary": summary,
        }

    def refresh_catalog(self) -> dict[str, Any]:
        """Light catalogue refresh (SECTION 03, E1): one catalogue read.

        Names-only diff against the registry. Steady state costs ONE
        ``symbols_get``-equivalent call and touches nothing else. When rows
        appeared or vanished, the FULL ``discover()`` runs (spec probes,
        states, retirement) and the caller should re-govern the universe.
        Names beyond the ``max_instruments`` admission cap are NOT churn: a
        capped-out symbol is uncatalogued, not new.
        """
        rows = self._raw_symbols()
        all_names = {n for n in (self._row_name(r) for r in rows) if n}
        admitted = {
            n
            for n in (self._row_name(r) for r in rows[: self.max_instruments])
            if n
        }
        registry_names = set(self.registry)
        appeared = {
            n
            for n in admitted
            if n not in registry_names
            or self.registry[n].state == InstrumentStateName.RETIRED
        }
        vanished = {
            n
            for n in registry_names - all_names
            if self.registry[n].state != InstrumentStateName.RETIRED
        }
        if not appeared and not vanished:
            return {
                "catalog_changed": False,
                "added": 0,
                "retired": 0,
                "catalog_size": len(all_names),
            }
        rep = self.discover()
        return {
            "catalog_changed": True,
            "added": rep.get("new", 0),
            "retired": rep.get("retired", 0),
            "catalog_size": len(all_names),
            "discover": rep,
        }

    def state_histogram(self) -> dict[str, int]:
        """Counts per lifecycle state — the reconciliation source for the dashboard."""
        hist: dict[str, int] = {}
        for st in self.registry.values():
            hist[st.state] = hist.get(st.state, 0) + 1
        return hist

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
    async def scan_cycle(
        self, tick_fetcher: Callable[[str], Any], *, budget: int | None = None
    ) -> dict[str, Any]:
        """One scan pass over the eligible instruments.

        SECTION 03 (E10): ``budget`` bounds how many instruments this pass
        touches (0/None = the full eligible set — the default). When a budget
        applies, selection is PRIORITISED (never-scanned instruments first, so
        new entries establish data) and FAIR (round-robin rotation across
        passes — no instrument starves). ``queue_depth`` reports the eligible
        population; ``scanned`` reports how many this pass actually touched.
        """
        t0 = time.perf_counter()
        # scan every STRUCTURALLY eligible instrument (even never-ticked ones);
        # eligible_symbols() below is the stricter "fresh + monitorable" view.
        eligible = [s for s, st in self.registry.items() if st.eligible]
        queue_depth = len(eligible)
        selected = self._select_scan_targets(eligible, budget)
        results = await asyncio.gather(
            *(self._refresh_one(sym, tick_fetcher) for sym in selected)
        )
        stale = [s for s, ok in zip(selected, results, strict=False) if not ok]
        dropped = sum(1 for s in selected if self.registry[s].last_tick is None)
        cycle_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "cycle_ms": round(cycle_ms, 2),
            "queue_depth": queue_depth,
            "scanned": len(selected),
            "stale": stale,
            "dropped": dropped,
            "per_symbol_ms": {s: round(self.registry[s].scan_latency_ms, 2) for s in selected},
        }

    def _select_scan_targets(self, eligible: list[str], budget: int | None) -> list[str]:
        """Prioritised + fair selection of this pass's scan targets (E10).

        Two fairness rules, both bounded:
        1. NEVER-SCANNED instruments establish data first (own round-robin
           cursor among themselves — a fresh surge cannot starve each other).
        2. The remaining slots follow a round-robin over the STABLE sorted
           eligible order, so every instrument is selected within
           ``ceil(N/budget)`` passes once it has data (no starvation).

        0/None budget = the full set every pass.
        """
        try:
            budget_n = int(budget) if budget else 0
        except (TypeError, ValueError):
            budget_n = 0
        ordered = sorted(eligible)
        if budget_n <= 0 or budget_n >= len(ordered):
            return ordered
        selected: list[str] = []
        never = [s for s in ordered if self.registry[s].last_tick is None]
        if never:
            c1 = getattr(self, "_scan_rr_never_cursor", 0) % max(1, len(never))
            rot = never[c1:] + never[:c1]
            take = rot[: min(len(never), budget_n)]
            selected.extend(take)
            self._scan_rr_never_cursor = (c1 + len(take)) % max(1, len(never))
        remaining = budget_n - len(selected)
        if remaining > 0:
            c2 = getattr(self, "_scan_rr_cursor", 0) % max(1, len(ordered))
            rot2 = ordered[c2:] + ordered[:c2]
            take2 = [s for s in rot2 if s not in set(selected)][:remaining]
            selected.extend(take2)
            self._scan_rr_cursor = (c2 + len(take2)) % max(1, len(ordered))
        return selected

    async def _refresh_one(self, symbol: str, tick_fetcher: Callable[[str], Any]) -> bool:
        async with self._sem:
            st = self.registry[symbol]
            if st.state not in (
                InstrumentStateName.RETIRED,
                InstrumentStateName.OPPORTUNITY_DETECTED,
                InstrumentStateName.SIGNAL_GENERATED,
            ):
                st.set_state(InstrumentStateName.SCANNING, "SCAN_PASS")
            t0 = time.perf_counter()
            try:
                tick = (
                    await tick_fetcher(symbol)
                    if asyncio.iscoroutinefunction(tick_fetcher)
                    else tick_fetcher(symbol)
                )
            except Exception as exc:
                tick = None
                st.last_fetch_error = f"{type(exc).__name__}: {exc}"
            st.scan_latency_ms = (time.perf_counter() - t0) * 1000.0
            if tick is None:
                st.last_fetch_error = st.last_fetch_error or "no tick returned"
                st.set_state(
                    InstrumentStateName.TEMPORARILY_UNAVAILABLE, "FETCH_FAILED"
                )
                return False
            bid = _f(getattr(tick, "bid", None) if not isinstance(tick, dict) else tick.get("bid"))
            ask = _f(getattr(tick, "ask", None) if not isinstance(tick, dict) else tick.get("ask"))
            # SECTION 03 (Circle-3 adversarial): a tick must be FINITE and
            # NON-INVERTED to count as data. NaN/inf or an inverted quote
            # (ask < bid — a broken/misbehaving feed) is a FETCH failure with
            # a precise reason, never analysis-ready material.
            if (
                bid is None
                or ask is None
                or not (math.isfinite(bid) and math.isfinite(ask))
            ):
                st.last_fetch_error = "tick missing/non-finite bid/ask"
                st.set_state(
                    InstrumentStateName.TEMPORARILY_UNAVAILABLE, "TICK_MISSING_BID_ASK"
                )
                return False
            if ask < bid:
                st.last_fetch_error = "inverted quote (ask < bid)"
                st.set_state(
                    InstrumentStateName.TEMPORARILY_UNAVAILABLE, "TICK_INVERTED_QUOTE"
                )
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
            st.last_fetch_error = ""  # recovered — never leave a stale error
            # SECTION 03 (E3): class-aware spread gate — the class's own pip
            # scale and cap; an unclassifiable instrument is LABELLED and never
            # gated by a wrong-class cap.
            cls = st.instrument_class or instrument_class(symbol, st.specs)
            st.instrument_class = cls
            pip = _CLASS_PIP.get(cls)
            cap = self.spread_caps.get(cls)
            if cls == "FX_JPY":
                cap = self.spread_caps.get("FX_JPY", self.spread_caps.get("FX"))
            if cls == "METAL":
                cap = self.spread_caps.get("METAL", self.spread_caps.get("XAU"))
            if pip is None or cap is None:
                st.execution_ready = True
                st.spread_gate = "SKIPPED_NO_CLASS" if pip is None else "SKIPPED_NO_CAP"
            else:
                spread_pips = (ask - bid) / pip
                st.execution_ready = spread_pips <= float(cap)
                st.spread_gate = "PASS" if st.execution_ready else "FAIL"
            st.set_state(InstrumentStateName.DATA_AVAILABLE, "FRESH_TICK")
            if st.eligible:
                st.set_state(InstrumentStateName.ANALYSIS_READY, "SPECS_OK_FRESH_DATA")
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

    def journal_transition(self, symbol: str, old_state: str, new_state: str, reason: str) -> None:
        """S13-1: append-only catalogue lifecycle history. Failure-isolated:
        a journal problem can never break scanning (logged once, never raised)."""
        path = self.history_journal_path
        if not path:
            return
        try:
            import json as _json
            import os as _os
            from datetime import UTC, datetime

            _os.makedirs(_os.path.dirname(path) or ".", exist_ok=True)
            row = {
                "ts_utc": datetime.now(UTC).isoformat(timespec="seconds"),
                "symbol": symbol,
                "from": old_state,
                "to": new_state,
                "reason": reason,
            }
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(_json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            logging.getLogger("nexus_scalp.application.live.multi_scanner").warning(
                "scanner.catalogue_history journal write failed (isolated)"
            )

    def _attach_hook(self, st: InstrumentState) -> InstrumentState:
        st.on_transition = self.journal_transition
        return st

    def save(self, path: str) -> None:
        """S13-1: atomic durable registry snapshot (tmp + rename, never a
        half-written file)."""
        import os as _os

        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(
                {"version": 1, "registry": {k: v.to_dict() for k, v in self.registry.items()}}, fh
            )
        _os.replace(tmp, path)

    def load(self, path: str) -> int:
        try:
            doc = json.load(open(path, encoding="utf-8"))
        except Exception:
            return 0
        n = 0
        for k, d in (doc.get("registry") or {}).items():
            if k not in self.registry:
                self.registry[k] = self._attach_hook(
                    InstrumentState(broker_symbol=k, canonical=d.get("canonical", k))
                )
                self.registry[k].specs = d.get("specs") or {}
                self.registry[k].eligible = bool(d.get("eligible"))
                self.registry[k].ineligible_reason = d.get("ineligible_reason", "")
                # SECTION 03 (E2): restore the recorded lifecycle state when
                # the record carries one (honest round-trip); a legacy record
                # without state fields is LABELLED as rehydrated — never
                # presented as a fresh catalogue discovery.
                if d.get("state") in ALL_INSTRUMENT_STATES:
                    self.registry[k].state = d["state"]
                    self.registry[k].state_reason = d.get("state_reason", "")
                else:
                    self.registry[k].state_reason = "REHYDRATED_LEGACY_RECORD"
                n += 1
        return n


def _specs_dict(info: Any) -> dict[str, Any]:
    if info is None:
        return {}
    if isinstance(info, dict):
        d = dict(info)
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
        # WMT5-C1 (found by the Windows-commissioning selftest, 2026-12-25):
        # EVERY production adapter (DirectMT5Adapter, RemoteMT5GatewayAdapter,
        # PaperAdapter) returns the domain SymbolInfo model whose contract-size
        # field is named ``trade_contract_size`` (domain/models.py) -- there
        # is NO ``contract_size`` attribute, so the comprehension above never
        # collected it and _structural_eligibility rejected EVERY broker
        # instrument as BAD_CONTRACT_SIZE (empty active universe at boot).
        # The name binding is repaired here; the BAD_CONTRACT_SIZE gate itself
        # is unchanged and still fails closed on a genuinely missing/zero size.
        if "contract_size" not in d and hasattr(info, "trade_contract_size"):
            try:
                d["contract_size"] = float(info.trade_contract_size or 0.0)
            except Exception:
                d["contract_size"] = 0.0
    out = dict(d)
    # dict-transport rows (remote/MCP) may carry the same alias under the
    # broker-native key; bind it identically so one law serves every adapter.
    if "contract_size" not in out and "trade_contract_size" in out:
        try:
            out["contract_size"] = float(out.get("trade_contract_size") or 0.0)
        except Exception:
            out["contract_size"] = 0.0
    if "trade_mode" in out and "trade_mode_ok" not in out:
        try:
            # MQL5 SYMBOL_TRADE_MODE: 0 = DISABLED is the only forbidden mode
            # (1/2/3 are direction/close constraints, 4 = FULL) — consistent
            # with providers.symbol_row_tradeable (the Section 02 shared law).
            # SECTION 03: the previous formula
            # ``int(mode) in (0, 4) or bool(mode)`` was ALWAYS True (a dead
            # gate) — INSTRUMENT_DISABLED was unreachable.
            out["trade_mode_ok"] = int(out["trade_mode"]) != 0
        except Exception:
            out["trade_mode_ok"] = True
    return out


def _f(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
