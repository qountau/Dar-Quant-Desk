"""Effective research-universe resolution (SECTION 12, S12-1; mandate §4).

The broker catalogue is the FINAL universe authority when a real connection
exists; the configured static list is demoted to a LABELLED fallback /
test fixture (never presented as discovered). Every resolution records its
source: BROKER_CATALOGUE or FALLBACK_STATIC.
"""

from __future__ import annotations

from typing import Any


def resolve_effective_research_universe(config_universe: list[str]) -> tuple[list[str], str]:
    """Return (universe, source). Never raises; never fabricates a catalogue."""
    try:
        from nexus_scalp.agents.gateway import TradingFloorGateway

        gw = TradingFloorGateway()
        st = gw.status
        if getattr(st, "connected", False) and str(getattr(st, "source", "")) in (
            "MT5_LIVE",
            "MT5_DEMO",
        ):
            syms = [s for s in (gw.catalog_symbols() or []) if isinstance(s, str) and s]
            if syms:
                # broker names may carry suffixes (EURUSDm): normalize the
                # research view to the catalogue's own names — the broker
                # is the authority on its symbols (mandate §4).
                return sorted(set(syms)), "BROKER_CATALOGUE"
            return list(config_universe), "FALLBACK_STATIC_EMPTY_CATALOGUE"
        return list(config_universe), "FALLBACK_STATIC_MT5_NOT_CONNECTED"
    except Exception:
        return list(config_universe), "FALLBACK_STATIC_ERROR"


def universe_resolution_record(config_universe: list[str]) -> dict[str, Any]:
    universe, source = resolve_effective_research_universe(config_universe)
    return {"universe": universe, "source": source, "count": len(universe)}
