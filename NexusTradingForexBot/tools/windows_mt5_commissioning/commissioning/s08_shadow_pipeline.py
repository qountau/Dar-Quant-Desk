"""s08 -- production SHADOW pipeline verification runner (mutations disabled).

Runs the ACTUAL analysis chain per representative instrument and records the
complete evidence chain from adapter tick -> production features -> model
compatibility -> honest signal/NO_TRADE reason -> risk context:

1. Real tick from the broker (production adapter, read-only guard).
2. Production feature computation (ScalpFeatureEngine.compute_from_bars over
   real broker M1 bars + BrokerSpec.from_symbol_info contract context).
3. Model availability + per-instrument compatibility through the production
   seams: ChampionManager discovery and the S06-1 instrument-binding gate
   (model_lifecycle.instrument_binding.artifact_serves_symbol) -- an XAUUSD
   artifact is NEVER assumed suitable for other instruments.
4. Honest policy evaluation: SignalPolicy.evaluate_probabilities with
   probabilities=None whenever no compatible model produced predictions --
   the production result is a NO_TRADE proposal with an explicit
   PROBS_UNAVAILABLE_DEGRADED reason. NO prediction is ever invented.
5. SHADOW execution-boundary evidence: production ExecutionMode.SHADOW +
   the ReadOnlyBrokerGuard tripwire (must be empty) -- no mutation possible.

Champion probabilities are NOT manufactured: if the champion artifact exists
and serves the symbol, this stage records its availability and binding
verdict, but running the full live inference tensor requires the live engine;
the honest recorded outcome for a read-only commissioning pass is the
degraded NO_TRADE path with its production reason.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult, ensure_import_path


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s08_shadow_pipeline",
        title="Production SHADOW pipeline: adapter -> features -> model compat -> honest NO_TRADE -> boundary",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        ensure_import_path()
        import dataclasses as _dc

        from nexus_scalp.application.live.symbol_context import BrokerSpec
        from nexus_scalp.features.scalp_features import ScalpFeatureEngine
        from nexus_scalp.model_lifecycle.instrument_binding import artifact_serves_symbol
        from nexus_scalp.signals.policy import SignalPolicy

        cfg = ctx["cfg"]
        symbols = (ctx.get("representative_symbols") or [])[:12]
        if not symbols:
            res.status = "SKIPPED"
            res.errors.append("no representative symbols -- run s03/s05 first")
            res.finished_utc = datetime.now(UTC).isoformat()
            return res

        policy = SignalPolicy()
        artifact = str(getattr(cfg.model, "model_artifact_path", "") or "")

        # champion availability (production lifecycle seam)
        champion_state: dict[str, Any] = {"artifact_path": artifact, "exists": False}
        try:
            from pathlib import Path

            champion_state["exists"] = bool(artifact) and Path(
                artifact if Path(artifact).is_absolute() else (Path.cwd() / artifact)
            ).exists()
        except Exception as exc:
            champion_state["error"] = str(exc)
        if not champion_state["exists"]:
            res.warnings.append(
                "champion artifact not found at the configured path -- every "
                "instrument will honestly report MODEL_UNAVAILABLE (this is "
                "the production behavior; provision a model later)"
            )

        chain_rows: list[dict[str, Any]] = []
        for sym in symbols:
            row: dict[str, Any] = {"symbol": sym}
            try:
                # 1. real tick (production seam, read-only guard)
                tick = adapter.get_last_tick(sym)
                row["tick"] = {
                    "bid": getattr(tick, "bid", None),
                    "ask": getattr(tick, "ask", None),
                    "timestamp": str(getattr(tick, "timestamp", "")),
                }

                # 2. production contract spec + feature computation over real bars
                info = adapter.get_symbol_info(sym)
                spec = BrokerSpec.from_symbol_info(info)
                row["broker_spec"] = {
                    "digits": getattr(spec, "digits", None),
                    "point": getattr(spec, "point", None),
                }
                bars = adapter.get_historical_bars(sym, "M1", 120)
                fe = ScalpFeatureEngine(
                    symbol=sym,
                    price_point=float(getattr(spec, "point", 0.0) or 0.0) or None,
                )
                fv = fe.compute_from_bars(bars, tick) if bars else None
                row["features"] = {
                    "bars_used": len(bars),
                    "vector_built": fv is not None,
                }

                # 3. model compatibility via production S06-1 binding gate
                serves, reason = artifact_serves_symbol(artifact, sym)
                row["model_compatibility"] = {
                    "artifact": artifact,
                    "serves_symbol": serves,
                    "reason": reason,
                    "champion_exists": champion_state.get("exists", False),
                }

                # 4. honest policy evaluation (probabilities=None -- no model
                #    predictions are ever invented during commissioning)
                if fv is not None:
                    proposal = policy.evaluate_probabilities(
                        current_tick=tick, probabilities=None, feature_vector=fv,
                        broker_spec=spec,
                    )
                    row["signal"] = {
                        "action": str(getattr(proposal, "action", "")),
                        "reason": str(getattr(proposal, "reason_code", "")),
                        "confidence": float(getattr(proposal, "confidence", 0.0) or 0.0),
                        "execution_id": str(getattr(proposal, "execution_id", "")),
                        "decision_stage": str(getattr(proposal, "decision_stage", "")),
                    }
                else:
                    row["signal"] = {"action": "NONE", "reason": "NO_FEATURES_NO_BARS"}
            except Exception as exc:
                row["error"] = str(exc)
            chain_rows.append(row)

        csv_path = writer.write_csv("shadow_pipeline_chain", chain_rows)
        if csv_path:
            res.csv_exports.append(str(csv_path.relative_to(writer.root)))

        tripwire = adapter.tripwire
        res.details = {
            "instruments_processed": len(chain_rows),
            "champion_state": champion_state,
            "execution_mode": str(cfg.execution.mode),
            "shadow_boundary": {
                "production_contract": (
                    "ExecutionMode.SHADOW = live data, live prediction, NO "
                    "execution (domain/enums.py); decision_executor BUG-212 "
                    "suppresses mutations with reason SHADOW_OBSERVATION_ONLY"
                ),
                "read_only_guard_tripwire_count": len(tripwire),
                "tripwire_events": tripwire,
            },
            "signals_summary": _signal_histogram(chain_rows),
            "note": (
                "NO signal is manufactured: with probabilities=None the "
                "production policy returns an honest NO_TRADE "
                "(PROBS_UNAVAILABLE_DEGRADED). Real model inference is "
                "verified in the separate engine soak (s08b) or later stages."
            ),
        }
        res.status = "PASS" if chain_rows and not tripwire else "FAIL"
        if tripwire:
            res.errors.append(
                "READ-ONLY GUARD TRIPWIRE NON-EMPTY -- a mutation attempt was "
                "blocked and recorded; this must be investigated"
            )
    except Exception as exc:
        res.errors.append(f"shadow pipeline verification crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res


def _signal_histogram(rows: list[dict[str, Any]]) -> dict[str, int]:
    hist: dict[str, int] = {}
    for r in rows:
        sig = r.get("signal") or {}
        key = f"{sig.get('action', '?')}|{sig.get('reason', r.get('error', '?'))}"
        hist[key] = hist.get(key, 0) + 1
    return hist
