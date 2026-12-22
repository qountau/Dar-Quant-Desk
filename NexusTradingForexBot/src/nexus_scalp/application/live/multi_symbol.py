"""Approved-universe resolution for the multi-symbol engine (mandate §4).

Owner-approved instruments vs broker catalogue: discovery NEVER grants
execution (execution = approved ∩ whitelisted ∩ risk-cleared). Broker suffix
normalization (``EURUSDm``) uses the adapter's ``resolve_symbol`` and the
shared symbol-fold helper from ``feature_contract.symbols_match``.

The existing ``MultiInstrumentScanner`` (application/live/multi_scanner.py)
remains the scan-cycle owner; this module supplies the approved universe and
per-symbol broker specs so each instrument gets its isolated
:class:`~nexus_scalp.application.live.symbol_context.SymbolContext`.
"""

from __future__ import annotations

import logging
from typing import Any

from nexus_scalp.application.live.feature_contract import _norm_symbol

logger = logging.getLogger(__name__)

#: Mandate 2026-12-21: initial owner-approved Forex universe (9 pairs).
APPROVED_FOREX_UNIVERSE: tuple[str, ...] = (
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "USDCHF",
    "AUDUSD",
    "USDCAD",
    "NZDUSD",
    "GBPJPY",
    "EURJPY",
)

#: Owner instruction 2026-12-21: gold is INCLUDED and tradable (the earlier
#: XAUUSD execution-disable is reversed by explicit owner order).
APPROVED_METALS_UNIVERSE: tuple[str, ...] = ("XAUUSD",)


def owner_universe(config: Any | None = None) -> list[str]:
    """Return the EXPLICIT OPERATOR SCOPE for the active universe.

    SECTION 1 (2026-12-22, master mandate D): an empty scope (the default)
    means NO restriction — the active universe is the BROKER CATALOGUE,
    filtered only by structural eligibility. A non-empty scope is an
    explicit, auditable operator restriction applied LOUDLY (every
    excluded instrument is recorded with reason ``OPERATOR_RESTRICTED``).
    The historical hardcoded nine-pair fallback is REMOVED: a static list
    must never be a final authority over the broker catalogue.
    """
    cfg_syms: list[str] = []
    try:
        cfg_syms = [
            str(s).upper()
            for s in (getattr(getattr(config, "execution", None), "enabled_symbols", None) or [])
            if s
        ]
    except Exception:
        cfg_syms = []
    return cfg_syms


def _APPROVED_FOREX() -> tuple[str, ...]:
    return APPROVED_FOREX_UNIVERSE


def _APPROVED_METALS() -> tuple[str, ...]:
    return APPROVED_METALS_UNIVERSE


def resolve_broker_symbol(adapter: Any, canonical: str) -> str | None:
    """Resolve a canonical symbol to the broker's real name (suffixes).

    Returns None when the broker does not offer the instrument at all.
    """
    resolver = getattr(adapter, "resolve_symbol", None)
    if callable(resolver):
        try:
            resolved = resolver(canonical)
            if resolved:
                return str(resolved)
        except Exception as err:
            logger.warning("[UNIVERSE] symbol resolve failed symbol=%s error=%s", canonical, err)
    # Direct probe via symbol info (many adapters resolve implicitly).
    probe = getattr(adapter, "get_symbol_info", None)
    if callable(probe):
        try:
            info = probe(canonical)
            if info is not None:
                return canonical
        except Exception:
            pass
    return None


def probe_broker_spelling(adapter: Any, canonical: str) -> str:
    """Empirically find the broker spelling the terminal actually serves.

    Tries the resolver result first, then common suffix spellings
    (``EURUSDm`` Exness-style), then the canonical name — the FIRST spelling
    whose ``get_symbol_info`` succeeds wins. Never guesses: falls back to the
    resolver result or the canonical name when nothing probes clean."""
    cands: list[str] = []
    resolved = resolve_broker_symbol(adapter, str(canonical))
    if resolved:
        cands.append(str(resolved))
    cands.extend([f"{canonical}m", f"{canonical}.", str(canonical)])
    seen: set[str] = set()
    probe = getattr(adapter, "get_symbol_info", None)
    if callable(probe):
        for cand in cands:
            if cand in seen:
                continue
            seen.add(cand)
            try:
                if probe(cand) is not None:
                    return cand
            except Exception:
                continue
    # Nothing probed clean: trust the resolver result, else the canonical
    # name — never an invented suffix.
    return str(resolved) if resolved else str(canonical)


def discover_universe(adapter: Any, config: Any | None = None) -> dict[str, Any]:
    """Resolve the ACTIVE universe from the BROKER CATALOGUE (mandate D).

    SECTION 1 (2026-12-22): the universe is dynamically discovered from the
    broker catalogue — a static list never silently overrides it. An
    explicit operator scope (``execution.enabled_symbols``; empty = none)
    restricts LOUDLY (recorded as ``OPERATOR_RESTRICTED``). When the
    adapter exposes no catalogue lister, the explicit scope IS the
    candidate set and the result is labelled ``TEST_ADAPTER`` — never
    presented as discovered.

    Returns {"approved": [canonical...], "resolved": {canon: broker},
    "missing": [scope entries the broker serves not], "restricted": {...},
    "catalog_size": N, "discovery": "REAL|TEST_ADAPTER"}.
    """
    scope = owner_universe(config)
    candidates: list[str] = []
    discovery = "TEST_ADAPTER"
    for name in (
        "_list_broker_symbols",
        "get_broker_symbols",
        "list_broker_symbols",
        "list_symbols",
    ):
        fn = getattr(adapter, name, None)
        if callable(fn):
            try:
                candidates = [str(s).strip() for s in (fn() or []) if str(s).strip()]
                discovery = "REAL"
                break
            except Exception:
                candidates = []
    if discovery == "TEST_ADAPTER" and scope:
        # No discovery source — the explicit scope is the candidate set.
        candidates = list(scope)
    resolved: dict[str, str] = {}
    restricted: dict[str, str] = {}
    for cand in candidates:
        # Convention (multi_scanner's): resolver(name) -> canonical identity.
        canon = str(cand)
        broker = str(cand)
        resolver = getattr(adapter, "resolve_symbol", None)
        if callable(resolver):
            try:
                r = resolver(cand)
                if isinstance(r, str) and r:
                    canon = r
            except Exception:
                pass
        if scope and not any(symbol_matches(cand, s) or symbol_matches(broker, s) for s in scope):
            restricted[broker] = "OPERATOR_RESTRICTED"  # LOUD, never silent
            continue
        resolved.setdefault(canon, broker)
    missing = [
        s for s in scope if not any(symbol_matches(s, c) or symbol_matches(s, b) for c, b in resolved.items())
    ]
    catalog_size = len(candidates) if discovery == "REAL" else -1
    return {
        "approved": list(resolved.keys()),
        "resolved": resolved,
        "missing": missing,
        "restricted": restricted,
        "catalog_size": catalog_size,
        "discovery": discovery,
    }

def symbol_matches(a: str | None, b: str | None) -> bool:
    """Re-export of the suffix/alias-tolerant fold (single source of truth)."""
    from nexus_scalp.application.live.feature_contract import symbols_match

    return symbols_match(a, b)


def fold_symbol(raw: str | None) -> str:
    return _norm_symbol(raw)
