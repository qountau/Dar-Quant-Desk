"""SECTION 06 — instrument/asset-class binding for model artifacts (S06-1).

Owner order (2026-12-25): "Do not assume an XAUUSD-specific model is
suitable for other instruments... An unavailable or incompatible model must
not block independent strategies that can validly analyse that instrument."

Before this module the live path served ONE champion artifact to every
instrument in the universe; the symbol binding was enforced only WHEN
DECLARED in artifact metadata (serving_contract S6-4), while the artifact
path convention itself (``.../scalp/<SYMBOL>/...`` — the trainer's own
layout) was never checked — an XAUUSD-trained artifact silently produced
probabilities for EURUSD/BTCUSD ticks.

Binding sources, in precedence order:
1. explicit artifact metadata/registry declaration (``symbol`` field);
2. the artifact PATH convention ``.../scalp/<SYMBOL>/...`` (uppercase
   alnum, 3-12 chars) — the trainer's canonical layout;
3. nothing -> UNBOUND_LEGACY (previous semantics preserved, but recorded).

A bound artifact NEVER serves a different instrument: the inference seam
returns UNAVAILABLE for that instrument (fail closed — never fabricated
predictions) while every other path for that instrument (scanning, context
state, position management) and every other instrument keeps running.
"""

from __future__ import annotations

import re
from pathlib import Path

_SEGMENT_RE = re.compile(r"^[A-Z0-9]{3,12}$")


def canonical_symbol(name: str | None) -> str:
    s = str(name or "").strip().upper()
    if s.endswith("M") and len(s) > 6:  # broker micro suffix (EURUSDm)
        s = s[:-1]
    return s


def artifact_bound_symbol(
    artifact_path: Path | str, declared_symbol: str | None = None
) -> str | None:
    """The instrument this artifact is bound to, or None (UNBOUND_LEGACY)."""
    if declared_symbol and str(declared_symbol).strip():
        return canonical_symbol(str(declared_symbol))
    parts = Path(str(artifact_path)).parts
    for i, part in enumerate(parts):
        if part.lower() == "scalp" and i + 1 < len(parts):
            candidate = parts[i + 1]
            if _SEGMENT_RE.match(candidate.upper()) and not candidate[0].isdigit():
                return canonical_symbol(candidate)
    return None


def artifact_serves_symbol(
    artifact_path: Path | str,
    symbol: str | None,
    *,
    declared_symbol: str | None = None,
    declared_asset_class: str | None = None,
    instrument_asset_class: str | None = None,
) -> tuple[bool, str]:
    """(serves, reason) — may this artifact produce predictions for symbol?"""
    bound = artifact_bound_symbol(artifact_path, declared_symbol)
    target = canonical_symbol(symbol)
    if bound is None:
        return True, "UNBOUND_LEGACY"
    if not target:
        return True, "NO_TARGET_SYMBOL"
    if bound == target:
        return True, "SYMBOL_MATCH"
    # a declared ASSET-CLASS binding can legitimately cover sibling instruments
    if declared_asset_class and instrument_asset_class:
        if str(declared_asset_class).strip().lower() == str(instrument_asset_class).strip().lower():
            return True, "ASSET_CLASS_MATCH"
    return False, "ARTIFACT_SYMBOL_MISMATCH"
