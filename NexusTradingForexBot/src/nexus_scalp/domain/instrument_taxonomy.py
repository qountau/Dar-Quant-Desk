"""Declared instrument taxonomy (SECTION 07, S7-3).

Deterministic, auditable classification of a symbol NAME into the S06 asset
class vocabulary (``model_lifecycle.serving_contract.DECLARED_ASSET_CLASSES``):
``forex / metals / gold / silver / indices / energy / commodities / crypto /
equities``.

This is a NAMING CONVENTION, not market data: a pure function of the symbol
string, returning ``None`` for unrecognized names — never a guess, never a
silent default. Callers that need a class for an unrecognized instrument must
leave it unknown and say so (e.g. broker ``symbol_info`` path classification
can override this when available).
"""

from __future__ import annotations

import re

#: Same vocabulary as model_lifecycle.serving_contract.DECLARED_ASSET_CLASSES
#: (kept literal here to avoid a domain->model_lifecycle import).
ASSET_CLASSES: frozenset[str] = frozenset(
    {
        "forex",
        "metals",
        "gold",
        "silver",
        "indices",
        "energy",
        "commodities",
        "crypto",
        "equities",
    }
)

_METAL_PREFIXES: tuple[tuple[str, str], ...] = (
    ("XAU", "gold"),
    ("GOLD", "gold"),
    ("XAG", "silver"),
    ("SILVER", "silver"),
    ("XPT", "metals"),
    ("XPD", "metals"),
    ("XCU", "metals"),
)

_CRYPTO_PREFIXES: tuple[str, ...] = (
    "BTC",
    "ETH",
    "XRP",
    "LTC",
    "BCH",
    "ADA",
    "DOGE",
    "SOL",
    "BNB",
    "XMR",
    "ZEC",
)

_INDEX_PREFIXES: tuple[str, ...] = (
    "US30",
    "US500",
    "US100",
    "NAS",
    "NDX",
    "SPX",
    "GER",
    "DE30",
    "UK100",
    "FTSE",
    "JP225",
    "NIKKEI",
    "AUS200",
    "HK50",
    "EU50",
    "F40",
    "ES35",
    "IT40",
)

_ENERGY_PREFIXES: tuple[str, ...] = (
    "WTI",
    "BRENT",
    "UKOIL",
    "USOIL",
    "OIL",
    "NATGAS",
    "NGAS",
    "GAS",
)

_EQUITY_PREFIXES: tuple[str, ...] = (
    "AAPL",
    "TSLA",
    "AMZN",
    "GOOG",
    "META",
    "MSFT",
    "NVDA",
)

#: Majors/minors/exotics: exactly TWO explicit currency codes back to back,
#: with an optional broker suffix (EURUSDm, EURUSDm2). Digits are KEPT in the
#: normalized name (index symbols like US30/JP225 carry significant digits).
_FX_PAIR_RE = re.compile(
    r"^(?:EUR|GBP|USD|JPY|CHF|AUD|NZD|CAD|SEK|NOK|DKK|PLN|CZK|HUF|TRY|ZAR|MXN|"
    r"SGD|HKD|CNH|THB|IDR|MYR|PHP|INR|KRW|BRL|CLP|COP|PEN|EGP|SAR|AED|"
    r"QAR|KWD|BHD|OMR|JOD|ILS|RON|BGN|HRK|ISK){2}[A-Z0-9]{0,3}$"
)

_COMMODITY_PREFIXES: tuple[str, ...] = (
    "CORN",
    "WHEAT",
    "SOYB",
    "SUGAR",
    "COFFEE",
    "COCOA",
    "COTTON",
    "RICE",
    "COPPER",
    "ALUMINUM",
    "PLATINUM",
    "PALLADIUM",
)


def classify_asset_class(symbol: str | None) -> str | None:
    """Classify a symbol name into the declared asset vocabulary.

    Deterministic prefix/pattern convention (longest specific match wins:
    gold/silver before generic metals, specific indices before any leftovers).
    Returns ``None`` for anything unrecognized — the caller must treat that as
    UNKNOWN, not as a default class.
    """
    # Keep digits (US30, JP225 carry them); strip punctuation/suffix noise.
    raw = re.sub(r"[^A-Z0-9]", "", str(symbol or "").upper())
    if not raw:
        return None
    for prefix, cls in _METAL_PREFIXES:
        if raw.startswith(prefix):
            return cls
    for prefix in _CRYPTO_PREFIXES:
        if raw.startswith(prefix):
            return "crypto"
    for prefix in _INDEX_PREFIXES:
        if raw.startswith(prefix):
            return "indices"
    for prefix in _ENERGY_PREFIXES:
        if raw.startswith(prefix):
            return "energy"
    for prefix in _EQUITY_PREFIXES:
        if raw.startswith(prefix):
            return "equities"
    for prefix in _COMMODITY_PREFIXES:
        if raw.startswith(prefix):
            return "commodities"
    if _FX_PAIR_RE.match(raw):
        return "forex"
    return None
