"""Model-feature contract enforcement (mission: inference accountability).

WHERE/WHY — 2026-12-21 live forensics (account 477970701) found the live
engine serving ``artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt`` — a
70D (scalp_v3) contract = Base 0..49 | News 50..59 | Liquidity 60..69 — while
``model.liquidity_features_enabled`` defaulted to False
(``configuration/config.py:156``). With the governor disabled the snapshot
producer early-returns (``live_engine.py`` ``_update_liquidity_snapshot``:
``if gov is None or not getattr(gov, "enabled", False): return``), so
``LiquidityGovernor.causal_state()`` stays ``INVALID`` forever
(``features/liquidity_runtime.py``: ``if self._last_snapshot is None: return
INVALID``), the tick-pipeline 70D gate (``application/live/tick_pipeline.py``:
``_liq_ok = _gov is not None and _gov.causal_state() == "VALID"``) never
passes, and inference NEVER runs: inference_seq stuck at 0,
model_input_hash="", every decision NO_TRADE / PROBS_UNAVAILABLE_DEGRADED
while the UI misleadingly said "WARMING_UP".

This module makes the contract explicit and fail-closed:

* ``apply_feature_contract_requirements`` — a loaded 70D contract REQUIRES
  its feature blocks: auto-enables the liquidity governor + news auto
  analysis when the operator left them at their defaults, and records an
  explicit ``MODEL_CONTRACT_UNSATISFIED`` violation (model must not serve
  silently) when the operator explicitly disabled a required block.
* ``check_symbol_contract`` / ``derive_artifact_symbol`` / ``tick_symbol_allowed``
  — artifact-path symbol vs execution symbol/whitelist gate. A model trained
  for XAUUSD must never silently produce probabilities for EURUSD
  (cross-symbol serving = fabricated intelligence). Broker suffixes
  (``EURUSDm``) and gold aliases (``GOLD``) match; unknown paths are recorded
  as UNKNOWN and allowed with a note (no metadata to contradict).
* ``inference_blocker_reason`` — the ONE honest string the health API shows
  instead of a stuck "WARMING_UP" when first inference is blocked.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: Gold is quoted under several broker names; all fold to XAUUSD.
_SYMBOL_ALIASES: dict[str, str] = {
    "XAUUSD": "XAUUSD",
    "XAU": "XAUUSD",
    "GOLD": "XAUUSD",
    "GOLDEUR": "XAUEUR",
}


class ModelSymbolMismatchError(RuntimeError):
    """The artifact's training symbol does not match the serving symbol set."""


def _norm_symbol(raw: str | None) -> str:
    """Canonical instrument key: uppercase ALPHANUMERIC (S6-8).

    Digits are part of instrument identity (US30 != US500 != US100, GER40 !=
    GER30): the historical letters-only normalization collapsed every
    digit-bearing symbol to a shared letter root and let a model declared
    for one index serve DIFFERENT indices — cross-instrument serving.
    Only separators (dots/underscores/dashes/spaces) are stripped.
    """
    if not raw:
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(raw).upper())


def symbols_match(a: str | None, b: str | None) -> bool:
    """Broker-suffix-tolerant symbol equality (``EURUSD`` == ``EURUSDm``).

    S6-8: suffix tolerance applies ONLY to alphabetic broker account suffixes
    (m/c/pro) of <=3 chars — a DIGIT difference is never a suffix
    (XAUUSD2 may be a different contract; US30/US500 differ in the root and
    must never match). When in doubt the answer is False: the tick gate then
    reports MODEL_NOT_AVAILABLE and the deterministic path serves — never a
    cross-instrument probability.
    """
    na, nb = _norm_symbol(a), _norm_symbol(b)
    if not na or not nb:
        return False
    na = _SYMBOL_ALIASES.get(na, na)
    nb = _SYMBOL_ALIASES.get(nb, nb)
    if na == nb:
        return True
    # Exness-style broker suffixes: EURUSD vs EURUSDm -> EURUSDM; accept an
    # ALPHABETIC <=3-char suffix on either side of the SAME root.
    if len(na) != len(nb):
        shorter, longer = (na, nb) if len(na) < len(nb) else (nb, na)
        if longer.startswith(shorter) and len(longer) - len(shorter) <= 3:
            suffix = longer[len(shorter):]
            return suffix.isalpha()
    return False


def derive_artifact_symbol(model_path: str | Path) -> str | None:
    """Training symbol for the artifact. Resolution order (SECTION 06, S6-4):

    1. an explicit ``symbol`` declared in the artifact's meta sidecar
       (``model.meta.json`` / stem-suffixed) — the AUTHORITATIVE declaration;
    2. the canonical artifact layout ``.../models/scalp/<SYMBOL>/<variant>/``
       path segment;
    3. None (unknown) — nothing to contradict, caller decides.

    Both sources agree on purpose: a meta declaration contradicted by a
    conforming path is a mismatch the load seam must see, so the meta value
    is preferred and the path remains the fallback for legacy artifacts.
    """
    p = Path(model_path)
    import json as _json

    for meta_path in (p.with_name("model.meta.json"), p.with_suffix(".meta.json")):
        try:
            if meta_path.exists():
                record = _json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(record, dict):
                    declared = str(record.get("symbol", "") or "").strip()
                    if declared:
                        return _norm_symbol(declared) or None
        except (OSError, ValueError):
            pass
    parts = p.parts
    for i, seg in enumerate(parts):
        if seg == "scalp" and i + 1 < len(parts) - 1:
            return _norm_symbol(parts[i + 1]) or None
    return None


def declaration_path_conflict(model_path: str | Path) -> dict[str, Any] | None:
    """S6-9: detect a meta-symbol declaration CONTRADICTING a conforming
    ``scalp/<SYM>/`` path segment.

    The meta declaration is authoritative (S6-4, pinned) — but an
    authoritative declaration that contradicts the bundle's own canonical
    layout is a TAMPER/corruption signal, not a silent override: the
    symbol field lives in the same ``model.meta.json`` that carries
    ``model_sha256``, so rewriting ONLY the symbol keeps the weights digest
    valid and would otherwise redirect a verified champion to a different
    instrument. Returns the conflict record, or None when the sources agree
    or either is absent. The load seam refuses on conflict
    (MODEL_SYMBOL_DECLARATION_CONFLICT).
    """
    p = Path(model_path)
    import json as _json

    meta_sym = None
    for meta_path in (p.with_name("model.meta.json"), p.with_suffix(".meta.json")):
        try:
            if meta_path.exists():
                record = _json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(record, dict):
                    declared = str(record.get("symbol", "") or "").strip()
                    if declared:
                        meta_sym = _norm_symbol(declared)
                        break
        except (OSError, ValueError):
            pass
    path_sym = None
    parts = p.parts
    for i, seg in enumerate(parts):
        if seg == "scalp" and i + 1 < len(parts) - 1:
            path_sym = _norm_symbol(parts[i + 1]) or None
            break
    if meta_sym and path_sym and not symbols_match(meta_sym, path_sym):
        return {
            "meta_symbol": meta_sym,
            "path_symbol": path_sym,
            "artifact": p.name,
        }
    return None


def check_symbol_contract(
    model_path: str | Path,
    execution_symbol: str | None,
    enabled_symbols: list[str] | None,
) -> dict[str, Any]:
    """Load-time verdict: may this artifact serve the configured universe?

    ok=False only when the artifact symbol matches NOTHING the engine trades
    (execution.symbol nor any enabled symbol) — a provably wrong model.
    ok=True with note MODEL_SYMBOL_UNKNOWN when the path carries no symbol.
    """
    model_symbol = derive_artifact_symbol(model_path)
    # S6-9: a meta declaration contradicting the bundle's own canonical path
    # is a tamper signal — refuse before any serving decision is made.
    conflict = declaration_path_conflict(model_path)
    if conflict:
        return {
            "ok": False,
            "reason": "MODEL_SYMBOL_DECLARATION_CONFLICT",
            "model_symbol": conflict["meta_symbol"],
            "execution_symbol": execution_symbol,
            "enabled_symbols": list(enabled_symbols or []),
            "conflict": conflict,
            "remedy": (
                f"meta declares symbol {conflict['meta_symbol']} but the "
                f"artifact lives under scalp/{conflict['path_symbol']}/ — a "
                "declaration contradicted by its own bundle layout is treated "
                "as tampering/corruption. Restore the original declaration or "
                "re-provision the artifact; serving is refused."
            ),
        }
    if not model_symbol:
        return {
            "ok": True,
            "reason": "MODEL_SYMBOL_UNKNOWN",
            "model_symbol": None,
            "execution_symbol": execution_symbol,
            "enabled_symbols": list(enabled_symbols or []),
            "note": "artifact path has no scalp/<SYM>/ segment; symbol check not possible",
        }
    candidates = [execution_symbol, *(enabled_symbols or [])]
    if not any(candidates):
        # SECTION 06 (S6-4): an EMPTY execution universe contradicts nothing —
        # the engine trades no instrument, so the artifact cannot serve one it
        # should not. The per-tick symbol gate (tick_symbol_allowed) is the
        # enforcement point once a universe exists; refusing here would only
        # brick a minimal/standby configuration at load.
        return {
            "ok": True,
            "reason": "MODEL_SYMBOL_UNKNOWN",
            "model_symbol": model_symbol,
            "execution_symbol": execution_symbol,
            "enabled_symbols": [],
            "note": "execution universe is empty; no configured instrument to "
            "contradict (the per-tick symbol gate enforces at serving time)",
        }
    if any(symbols_match(model_symbol, c) for c in candidates if c):
        return {
            "ok": True,
            "reason": "MODEL_SYMBOL_MATCH",
            "model_symbol": model_symbol,
            "execution_symbol": execution_symbol,
            "enabled_symbols": list(enabled_symbols or []),
        }
    return {
        "ok": False,
        "reason": "MODEL_SYMBOL_MISMATCH",
        "model_symbol": model_symbol,
        "execution_symbol": execution_symbol,
        "enabled_symbols": list(enabled_symbols or []),
        "remedy": (
            f"the artifact is trained for {model_symbol} but the engine trades "
            f"{execution_symbol or '(none)'} / {list(enabled_symbols or [])}. "
            f"Set execution.symbol to {model_symbol} or provision a model for "
            "the configured symbol — cross-symbol serving is never allowed."
        ),
    }


def tick_symbol_allowed(engine: Any, tick_symbol: str | None) -> bool:
    """Per-tick gate: only the model's own symbol may consume its probabilities.

    Fail-closed (mandate "inference NEVER fabricates"): an artifact that does
    not declare its training symbol is only ever legitimate for the PRIMARY
    symbol (legacy single-symbol behavior); every other instrument is
    MODEL_NOT_AVAILABLE and gets the deterministic stage instead — never a
    cross-pair model's probabilities.
    """
    serving = getattr(engine, "_serving_model_symbol", None)
    if not serving:
        return symbols_match(
            str(getattr(engine, "_primary_symbol", "") or ""), tick_symbol
        )
    return symbols_match(serving, tick_symbol)


def apply_feature_contract_requirements(engine: Any) -> dict[str, Any]:
    """Satisfy (or loudly refuse) the loaded model's feature-block contract.

    A 70D contract REQUIRES the News 50..59 + Liquidity 60..69 blocks. The
    historical defaults disabled both while the DEFAULT artifact
    (``configuration/config.py:146``) is the 70D model — the contradiction
    that froze inference at seq 0. Policy:

    * block at DEFAULT (no explicit operator choice) -> auto-enable, logged.
    * block EXPLICITLY disabled via the settings DB row -> do NOT override;
      record MODEL_CONTRACT_UNSATISFIED so health reports the refusal
      instead of a phantom "WARMING_UP".
    """
    summary: dict[str, Any] = {"dim": None, "auto_enabled": [], "violations": []}
    try:
        dim = int(getattr(engine, "effective_feature_dim", 50) or 50)
    except Exception:
        dim = 50
    summary["dim"] = dim
    if dim != 70:
        return summary

    svc = getattr(engine, "settings_service", None)
    if svc is None:
        try:
            from nexus_scalp.configuration.settings_service import load_settings_service

            svc = load_settings_service()
        except Exception:
            svc = None

    def _explicit(key: str) -> bool:
        try:
            row = svc.db.get(key) if svc is not None else None
            return row is not None
        except Exception:
            return False

    def _explicitly_off(key: str) -> bool:
        try:
            row = svc.db.get(key) if svc is not None else None
            return row is not None and not bool(row.value)
        except Exception:
            return False

    # ---- Liquidity block (60..69) -------------------------------------
    gov = getattr(engine, "liquidity_governor", None)
    if gov is not None and not getattr(gov, "enabled", False):
        if _explicitly_off("model.liquidity_features_enabled"):
            summary["violations"].append(
                "MODEL_CONTRACT_UNSATISFIED: 70D model requires the liquidity "
                "block but model.liquidity_features_enabled is explicitly "
                "disabled in settings — enable it or switch to a 50D model"
            )
        else:
            try:
                gov.set_enabled(True)
                # SECTION 04 (S4-2): the toggle is GLOBAL — every per-instrument
                # governor reflects it (the persisted row is written once).
                for _cctx in (getattr(engine, "_symbol_contexts", None) or {}).values():
                    _cg = getattr(_cctx, "liquidity_governor", None)
                    if _cg is not None and _cg is not gov:
                        try:
                            _cg.set_enabled(True)
                        except Exception:
                            pass
                summary["auto_enabled"].append("liquidity_features_enabled")
                logger.info(
                    "[LIQUIDITY] event=AUTO_ENABLED_BY_CONTRACT reason=MODEL_REQUIRES_70D "
                    "(70D contract needs the liquidity block; set_enabled persists the "
                    "real setting so the UI toggle reflects it)"
                )
            except Exception as en_err:
                summary["violations"].append(
                    f"MODEL_CONTRACT_UNSATISFIED: could not enable liquidity block ({en_err})"
                )

    # ---- News block (50..59) ------------------------------------------
    if not bool(getattr(engine, "_news_auto_analysis_enabled", False)):
        if _explicitly_off("news.auto_analysis_enabled"):
            summary["violations"].append(
                "MODEL_CONTRACT_UNSATISFIED: 70D model requires the news block "
                "but news.auto_analysis_enabled is explicitly disabled in "
                "settings — enable it or switch to a 50D model"
            )
        else:
            engine._news_auto_analysis_enabled = True
            worker = getattr(engine, "news_worker", None)
            if worker is not None:
                worker.auto_analysis_enabled = True
            summary["auto_enabled"].append("news.auto_analysis_enabled")
            logger.info(
                "[NEWS] event=AUTO_ANALYSIS_ENABLED_BY_CONTRACT reason=MODEL_REQUIRES_70D "
                "(70D contract needs real news context; ingest-only mode can never "
                "produce usable context)"
            )
    if _explicit("model.liquidity_features_enabled") or _explicit("news.auto_analysis_enabled"):
        summary["operator_settings_present"] = True

    prev = list(getattr(engine, "_feature_contract_violations", []) or [])
    engine._feature_contract_violations = summary["violations"]
    for v in summary["violations"]:
        if v not in prev:
            logger.critical("[MODEL_CONTRACT] event=VIOLATION detail=%s", v)
    return summary


def inference_blocker_reason(engine: Any, tick_symbol: str | None = None) -> str:
    """The single honest reason first inference is blocked — '' when flowing.

    Replaces the misleading perpetual "WARMING_UP" detail in /api/status:
    a hard contract/symbol/liquidity block is DEGRADED-with-reason, never a
    warmup claim (accountability mission 2026-12-21).
    """
    refused = getattr(engine, "_model_serving_refused", None)
    if refused:
        return str(refused)
    viol = list(getattr(engine, "_feature_contract_violations", []) or [])
    if viol:
        return viol[0]
    if not bool(getattr(engine, "_inference_enabled", False)) or (
        getattr(engine, "warmup_state", "WARMING_UP") != "READY"
    ):
        return f"HTF warmup incomplete (warmup_state={getattr(engine, 'warmup_state', '?')})"
    try:
        dim = int(getattr(engine, "effective_feature_dim", 50) or 50)
    except Exception:
        dim = 50
    if dim == 70:
        # SECTION 04 (S4-2): the causal gate reads THIS tick symbol's
        # governor (tick_symbol in scope) — never another instrument's state.
        gov = None
        if tick_symbol:
            try:
                _fctx = engine._ctx_for(tick_symbol)
                gov = getattr(_fctx, "liquidity_governor", None)
            except Exception:
                gov = None
        if gov is None:
            gov = getattr(engine, "liquidity_governor", None)
        causal = None
        if gov is not None:
            fn = getattr(gov, "causal_state", None)
            causal = fn() if callable(fn) else None
        if causal != "VALID":
            why = (
                "governor disabled"
                if gov is not None and not getattr(gov, "enabled", False)
                else "no fresh snapshot"
            )
            return f"liquidity block not VALID (causal_state={causal}, {why})"
    sym = tick_symbol
    if sym is None:
        last_tick = getattr(engine, "_last_tick", None)
        sym = getattr(last_tick, "symbol", None)
    if sym and not tick_symbol_allowed(engine, sym):
        serving = getattr(engine, "_serving_model_symbol", "?")
        return f"model serves {serving} only; tick symbol {sym} (MODEL_SYMBOL_MISMATCH)"
    return ""
