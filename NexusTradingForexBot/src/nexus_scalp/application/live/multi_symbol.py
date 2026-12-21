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
    """The owner-approved canonical universe.

    Order: execution.enabled_symbols when explicitly configured (the owner's
    live whitelist is authoritative), else the mandate default = 9 Forex
    pairs + XAUUSD.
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
    if cfg_syms:
        # Preserve the owner's configured order but always allow the mandate
        # metals set if listed; nothing outside the config is auto-added.
        return cfg_syms
    return [*_APPROVED_FOREX(), *_APPROVED_METALS()]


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
    """Intersect the owner universe with the broker catalogue.

    Returns {"approved": [...], "resolved": {canon: broker_symbol},
    "missing": [...], "catalog_size": N, "discovery": "REAL|TEST_ADAPTER"}.
    Broker discovery never expands the universe — it only shrinks it to what
    the broker actually offers.
    """
    approved = owner_universe(config)
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for canon in approved:
        broker = resolve_broker_symbol(adapter, canon)
        if broker:
            # Suffix-tolerant identity: EURUSD canon -> EURUSDM broker is fine.
            resolved[canon] = broker
        else:
            missing.append(canon)
    catalog_size = -1
    lister = getattr(adapter, "_list_broker_symbols", None) or getattr(
        adapter, "list_symbols", None
    )
    if callable(lister):
        try:
            catalog_size = len(list(lister()))
        except Exception:
            catalog_size = -1
    return {
        "approved": approved,
        "resolved": resolved,
        "missing": missing,
        "catalog_size": catalog_size,
        "discovery": "REAL" if catalog_size >= 0 else "TEST_ADAPTER",
    }


def symbol_matches(a: str | None, b: str | None) -> bool:
    """Re-export of the suffix/alias-tolerant fold (single source of truth)."""
    from nexus_scalp.application.live.feature_contract import symbols_match

    return symbols_match(a, b)


def fold_symbol(raw: str | None) -> str:
    return _norm_symbol(raw)
