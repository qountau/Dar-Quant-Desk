"""GrokStrategyResearchAgent — genuine xAI Grok strategy-research integration.

Mandate §6/§11: the Strategy Research and Testing Agent must have a GENUINE
integration with Grok from xAI. This module is that integration's request
side; it connects to the EXISTING candidate lifecycle:

    GrokStrategyResearchAgent.run_once()
        -> authenticated POST {api_base_url}{responses_path}   (GrokConfig)
        -> response metadata recorded (provider/model/response id/timestamps)
        -> parsed proposals written through QueueManager.write_package()
           into the SAME ingestion -> registry -> status_manager lifecycle
           (every proposal enters as an UNVERIFIED_HYPOTHESIS — the
           status_manager's FORBIDDEN_STATUSES make self-approval impossible)

Hard rules (enforced here, not by convention):
  * Grok is a source of HYPOTHESES ONLY. This module has NO order path, NO
    risk-limit access, NO promotion authority. It never imports execution.
  * Honest degradation: missing model/credential/network -> structured
    BLOCKED error envelopes. A response is NEVER fabricated; a mock exists
    only in unit tests (injected transport), clearly labelled.
  * Secrets: the bearer key is resolved via GrokConfig.resolve_credential()
    (env:XAI_API_KEY or approved secret store) and is never logged, stored
    in the journal, or included in any error detail.
  * Slow/async by contract: invoked from research cadence or operator CLI,
    never from the tick or order-safety path.

API surface (official docs inspected 2026-12-24; see register):
    POST https://api.grok.com/v1/responses  (GrokConfig.api_base_url + .responses_path;
                                          owner directive 2026-12-24, current official docs)
    Authorization: Bearer $XAI_API_KEY
    {"model": "<configurable>", "input": [{"role": "system"|"user", "content": ...}]}
    -> {"id": ..., "model": ..., "created_at": ..., "output": [ {content:[{type,text}] } ]}
Retries: 3 attempts, exponential backoff, ONLY on 429/5xx/transport errors;
401/403 fail immediately as BLOCKED_AUTH (never retry a credential failure).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nexus_scalp.agents.contracts import envelope, error_envelope, now_iso
from nexus_scalp.observability.logging import get_logger

logger = get_logger("nexus_scalp.strategy_research.grok_agent")

PROVIDER = "xai_grok"
PROPOSAL_STATUS = "UNVERIFIED_HYPOTHESIS"
_MAX_ATTEMPTS = 3
_BACKOFF_SEC = (1.0, 3.0)
_TIMEOUT_SEC = 30.0
_JOURNAL_DEFAULT = Path("artifacts") / "strategy_research" / "grok_requests.jsonl"

PROMPT_VERSION = "prompt-v2"
CONTEXT_VERSION = "ctx-v1"

_SYSTEM_PROMPT = (
    "You are Grok, acting strictly as a strategy-research assistant for the "
    "Dar Quant Desk trading system. Propose TESTABLE strategy hypotheses "
    "only. You have no execution or risk authority and nothing you return is "
    "approved. Reply with a single JSON object (no prose outside JSON) of "
    "shape {\"proposals\": [ {...} ]}. Each proposal MUST contain: "
    "strategy_id, title, strategy_family, intended_assets (uppercase symbols "
    "chosen ONLY from the provided research universe), intended_regimes, "
    "timeframes ({\"entry\": [...], \"context\": [...]}), indicators (list "
    "of {name, params, timeframe}; name in EMA/SMA/WMA/RSI/ATR/ADX/MACD/"
    "BBANDS/VOLUME), entry_rules and exit_rules as MACHINE rules — lists of "
    "{id, operator, left, right, evaluation, params} where operator is one "
    "of greater_than, less_than, greater_or_equal, less_or_equal, equals, "
    "not_equals, crosses_above, crosses_below, in_range, outside_range, "
    "new_high, rising, falling, volume_spike, spread_ok and evaluation is "
    "candle_close; operands may reference declared indicators like "
    "EMA_8_M5 or reserved series open/high/low/close/volume/current_spread. "
    "Also REQUIRED: stop_loss {type,value[,atr_period]} with type one of "
    "fixed_pips/atr_multiple/structure/percentage/none; take_profit "
    "{type,value[,risk_reward_ratio]} with type one of fixed_pips/"
    "atr_multiple/risk_reward/structure/trailing/none; plus "
    "spread_volatility_constraints, invalidation_conditions, assumptions, "
    "known_failure_modes, implementation_notes, suggested_tests. Proposals "
    "whose logic cannot be expressed in this vocabulary will be rejected."
)


def _re_sub(raw: str) -> str:
    import re as _re

    return _re.sub(r"[^A-Za-z0-9._\-]", "_", str(raw))[:80] or "proposal"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class GrokStrategyResearchAgent:
    """Authenticated Grok research client wired into the candidate lifecycle."""

    name = "grok_strategy_research"

    def __init__(
        self,
        config: Any | None = None,
        queue: Any | None = None,
        transport: Callable[[str, dict, dict, float], dict] | None = None,
        journal_path: Path | str | None = None,
        registry: Any | None = None,
        research_universe: list[str] | None = None,
    ) -> None:
        if config is None:
            try:
                from nexus_scalp.configuration.config import AppConfig

                config = AppConfig().grok
            except Exception:
                from nexus_scalp.configuration.config import GrokConfig

                config = GrokConfig()
        self.config = config
        self.queue = queue
        #: transport(url, headers, body, timeout) -> {"status": int, "body": dict}
        #: Injectable ONLY for unit tests (mandate §6: mock in unit tests is
        #: acceptable and is NOT proof of live integration).
        self._transport = transport or self._http_post
        self._journal_path = Path(journal_path) if journal_path else _JOURNAL_DEFAULT
        self.registry = registry
        self.research_universe = list(research_universe) if research_universe else None

    # ---- honest readiness ------------------------------------------------
    def status(self) -> dict[str, Any]:
        try:
            state, detail = self.config.resolve_credential()
        except Exception as exc:  # config shape failure is still BLOCKED, never a guess
            state, detail = "BLOCKED_CONFIG_ERROR", f"grok config error: {type(exc).__name__}"
        return {
            "provider": PROVIDER,
            "state": state,
            "detail": detail,
            "enabled": bool(getattr(self.config, "enabled", False)),
            "api_base_url": getattr(self.config, "api_base_url", ""),
            "responses_path": getattr(self.config, "responses_path", ""),
            "model": getattr(self.config, "model", "") or None,
            "checked_at": _utc_now(),
        }

    # ---- request construction -------------------------------------------
    def build_research_request(self, context: dict[str, Any]) -> str:
        """Assemble the §6 research context into the user prompt."""
        ctx = dict(context or {})
        payload = {
            "broker_instruments_and_asset_classes": ctx.get("instruments", []),
            "supported_timeframes_and_features": ctx.get("timeframes_features", {}),
            "current_strategies_and_known_weaknesses": ctx.get("strategies", []),
            "historical_market_context": ctx.get("market_context", {}),
            "research_gaps": ctx.get("research_gaps", []),
            "approved_risk_mandate": ctx.get("risk_mandate", {}),
            "constraints": {
                "proposals_are_unverified_hypotheses": True,
                "no_risk_limit_changes": True,
                "no_execution_authority": True,
            },
        }
        return (
            "Research context (JSON):\n"
            + json.dumps(payload, ensure_ascii=False, default=str)[:120_000]
            + "\n\nPropose up to 3 strategy hypotheses filling the research gaps. "
            "Return ONLY the JSON object described in the system message."
        )

    # ---- the one entry point --------------------------------------------
    def run_once(
        self,
        context: dict[str, Any] | None = None,
        *,
        submit_to_pipeline: bool = True,
    ) -> dict[str, Any]:
        """One genuine research request. Never raises; never fabricates."""
        st = self.status()
        if st["state"] != "CONFIGURED":
            self._journal({"event": "BLOCKED", "state": st["state"], "detail": st["detail"]})
            return error_envelope(st["state"], st["detail"], source=PROVIDER)
        if not st["enabled"]:
            detail = "grok.enabled is false — set it in runtime config to permit research requests"
            self._journal({"event": "BLOCKED", "state": "BLOCKED_DISABLED", "detail": detail})
            return error_envelope("BLOCKED_DISABLED", detail, source=PROVIDER)

        url = str(self.config.api_base_url).rstrip("/") + str(
            getattr(self.config, "responses_path", "/v1/responses")
        )
        api_key = self._resolve_key()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        ctx = dict(context or {})
        context_version = str(ctx.get("context_version") or CONTEXT_VERSION)
        body = {
            "model": str(self.config.model),
            "input": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": self.build_research_request(ctx)},
            ],
        }

        started = time.monotonic()
        raw, err = self._request_with_retries(url, headers, body)
        latency_ms = round((time.monotonic() - started) * 1000.0, 1)
        if err is not None:
            self._journal(
                {
                    "event": "REQUEST_FAILED",
                    "error": err,
                    "model": str(self.config.model),
                    "latency_ms": latency_ms,
                }
            )
            return error_envelope("PROVIDER_REQUEST_FAILED", err, source=PROVIDER)

        meta = {
            "provider": PROVIDER,
            "context_version": context_version,
            "prompt_version": PROMPT_VERSION,
            "endpoint": url,
            "model_requested": str(self.config.model),
            "model_responded": raw.get("model"),
            "response_id": raw.get("id"),
            "created_at": raw.get("created_at"),
            "latency_ms": latency_ms,
            "received_at": _utc_now(),
        }
        text = self._extract_text(raw)
        proposals, parse_error = self._parse_proposals(text)

        submitted: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []
        if submit_to_pipeline and proposals:
            submitted, rejected = self._submit_proposals(proposals, meta)

        self._journal(
            {
                "event": "RESPONSE",
                **{k: v for k, v in meta.items()},
                "proposals_parsed": len(proposals),
                "parse_error": parse_error,
                "submitted": [s.get("strategy_id") for s in submitted],
                "rejected": [
                    {"strategy_id": r.get("strategy_id"), "reasons": r.get("reasons")}
                    for r in rejected
                ],
            }
        )
        return envelope(
            {
                "proposals": proposals,
                "parse_error": parse_error,
                "submitted_to_candidate_lifecycle": submitted,
                "rejected_proposals": rejected,
                "raw_text_present": bool(text),
            },
            source=PROVIDER,
            extra={"provider_metadata": meta, "proposal_status": PROPOSAL_STATUS},
        )

    # ---- internals -------------------------------------------------------
    def _resolve_key(self) -> str:
        src = str(getattr(self.config, "api_key_source", "") or "")
        if src.startswith("env:"):
            import os

            return os.environ.get(src[4:], "") or ""
        if src == "secret_store":
            try:
                from nexus_scalp.settings.secret_store import get_secret

                return str(get_secret("grok_api_key") or "")
            except Exception:
                return ""
        return ""

    def _request_with_retries(
        self, url: str, headers: dict, body: dict
    ) -> tuple[dict[str, Any] | None, str | None]:
        last_err = "unknown"
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                res = self._transport(url, headers, body, _TIMEOUT_SEC)
            except Exception as exc:
                last_err = f"transport error: {type(exc).__name__}"
                if attempt < _MAX_ATTEMPTS:
                    time.sleep(_BACKOFF_SEC[min(attempt - 1, len(_BACKOFF_SEC) - 1)])
                continue
            status = int(res.get("status", 0) or 0)
            if status == 200:
                return dict(res.get("body") or {}), None
            if status in (401, 403):
                # A credential failure is final — never retried, never fabricated.
                return None, f"BLOCKED_AUTH (HTTP {status}) — credential rejected by provider"
            last_err = f"HTTP {status}"
            if status == 429 or status >= 500:
                if attempt < _MAX_ATTEMPTS:
                    time.sleep(_BACKOFF_SEC[min(attempt - 1, len(_BACKOFF_SEC) - 1)])
                continue
            return None, f"provider rejected request ({last_err})"
        return None, f"retries exhausted: {last_err}"

    @staticmethod
    def _extract_text(raw: dict[str, Any]) -> str:
        out = raw.get("output")
        chunks: list[str] = []
        if isinstance(out, list):
            for item in out:
                for c in (item or {}).get("content", []) or []:
                    t = (c or {}).get("text")
                    if isinstance(t, str):
                        chunks.append(t)
        if not chunks and isinstance(raw.get("output_text"), str):
            chunks.append(raw["output_text"])
        return "\n".join(chunks)

    @staticmethod
    def _parse_proposals(text: str) -> tuple[list[dict[str, Any]], str | None]:
        if not text.strip():
            return [], "empty response text"
        candidate = text.strip()
        if candidate.startswith("```"):
            candidate = candidate.strip("`")
            if candidate.lower().startswith("json"):
                candidate = candidate[4:].lstrip()
        try:
            doc = json.loads(candidate)
        except Exception:
            start, end = candidate.find("{"), candidate.rfind("}")
            if start < 0 or end <= start:
                return [], "response is not JSON"
            try:
                doc = json.loads(candidate[start : end + 1])
            except Exception:
                return [], "response JSON parse failed"
        props = doc.get("proposals") if isinstance(doc, dict) else None
        if not isinstance(props, list):
            return [], "response JSON has no 'proposals' list"
        clean = [p for p in props if isinstance(p, dict)]
        return clean, (None if clean else "proposals list empty or malformed")

    def _submit_proposals(
        self, proposals: list[dict[str, Any]], meta: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Convert viable proposals into VALID v2 packages for the EXISTING
        candidate lifecycle queue; reject everything else WITH REASONS
        (mandate §12: invalid/malformed/unsupported proposals are rejected
        with durable reasons, never silently dropped)."""
        from .proposal_converter import convert_proposal_to_package

        submitted: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []
        if self.queue is None:
            return submitted, rejected
        universe = self.research_universe
        if not universe:
            try:
                from .config import load_config

                universe = load_config(
                    Path("configs") / "strategy_research_config.json"
                ).research_universe
            except Exception:
                universe = []
        for i, prop in enumerate(proposals):
            sid_hint = str(
                (prop.get("strategy_id") if isinstance(prop, dict) else None)
                or f"GROK_HYP_{int(time.time())}_{i}"
            )
            if isinstance(prop, dict) and not prop.get("proposal_version"):
                prop["proposal_version"] = f"v1.{i}"
            run_id = f"GROK-{meta.get('response_id') or int(time.time())}"[:120]
            package, reasons = convert_proposal_to_package(
                prop if isinstance(prop, dict) else {},
                provider_metadata=meta,
                research_universe=list(universe or []),
                research_run_id=run_id,
                context_version=str(meta.get("context_version") or CONTEXT_VERSION),
                prompt_version=str(meta.get("prompt_version") or PROMPT_VERSION),
            )
            if package is None:
                rejected.append({"strategy_id": sid_hint, "reasons": reasons})
                # Durable rejection: registry audit (when available) + a
                # rejected/ record file — a failed candidate stays rejected
                # with reasons (§12), even if it never became a candidate.
                try:
                    if self.registry is not None:
                        self.registry.log_rejection(
                            sid_hint, None, "PROPOSAL_NOT_CONVERTIBLE",
                            {"reasons": reasons, "provider_metadata": meta},
                        )
                    rej_dir = Path(getattr(self.queue, "rejected_dir", "data/strategy_research/rejected"))
                    rej_dir.mkdir(parents=True, exist_ok=True)
                    safe = _re_sub(sid_hint)
                    with open(rej_dir / f"{safe}.proposal_rejected.json", "w", encoding="utf-8") as f:
                        json.dump(
                            {
                                "strategy_id": sid_hint,
                                "code": "PROPOSAL_NOT_CONVERTIBLE",
                                "reasons": reasons,
                                "provider_metadata": meta,
                                "proposal": prop,
                            },
                            f, indent=2, ensure_ascii=False, default=str,
                        )
                except Exception as exc:
                    logger.error("[GROK_RESEARCH] rejection record failed (isolated)", error=str(exc))
                continue
            try:
                path = self.queue.write_package(package)
                submitted.append(
                    {
                        "strategy_id": package["strategy_id"],
                        "queue_file": str(path),
                        "proposal_version": package["research_sources"][0]["notes"][:0]
                        or (prop.get("proposal_version") if isinstance(prop, dict) else None),
                    }
                )
            except Exception as exc:
                logger.error(
                    "[GROK_RESEARCH] queue submission failed (isolated)",
                    strategy_id=sid_hint,
                    error=str(exc),
                )
                rejected.append({"strategy_id": sid_hint, "reasons": [f"queue write failed: {exc}"]})
        return submitted, rejected

    def _journal(self, row: dict[str, Any]) -> None:
        """Append-only evidence journal. NEVER contains the API key."""
        try:
            self._journal_path.parent.mkdir(parents=True, exist_ok=True)
            safe = {k: v for k, v in row.items() if "authorization" not in str(k).lower()}
            safe.setdefault("ts_utc", now_iso())
            safe.setdefault("agent", self.name)
            with open(self._journal_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(safe, ensure_ascii=False, default=str) + "\n")
        except Exception:
            logger.warning("[GROK_RESEARCH] journal write failed (isolated)")

    @staticmethod
    def _http_post(url: str, headers: dict, body: dict, timeout: float) -> dict[str, Any]:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = resp.read().decode("utf-8", "replace")
                try:
                    parsed = json.loads(payload)
                except Exception:
                    parsed = {"raw_text": payload}
                return {"status": int(getattr(resp, "status", 200) or 200), "body": parsed}
        except urllib.error.HTTPError as he:  # HTTP status from provider
            try:
                parsed = json.loads(he.read().decode("utf-8", "replace"))
            except Exception:
                parsed = {}
            return {"status": int(he.code), "body": parsed}


def make_default_grok_agent(queue: Any | None = None) -> GrokStrategyResearchAgent:
    """Composition helper: real GrokConfig + existing QueueManager."""
    if queue is None:
        try:
            from nexus_scalp.strategy_research.queue_manager import QueueManager

            queue = QueueManager()
        except Exception:
            queue = None
    return GrokStrategyResearchAgent(queue=queue)
