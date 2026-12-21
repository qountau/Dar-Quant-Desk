"""LiveEngine composition of read-only MT5 evidence, risk, reservations and history.

This module never submits broker mutations. It obtains evidence from the already
connected read adapter and treats every failed/ambiguous read as a veto. The
Dar production policy intentionally remains deny-all while unapproved market
controls (news, volatility, currency concentration) or an EAT baseline are
missing.
"""

from __future__ import annotations

import hashlib
import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from nexus_scalp.execution.local_authorization import account_fingerprint
from nexus_scalp.risk.portfolio_guard import (
    DurableEntryCounter,
    EntryEvidence,
    PositionRisk,
    RiskDecision,
    eat_day,
    evaluate_entry,
)

# Approved production values. Deliberately not read from mutable test defaults.
RISK_PER_TRADE_PCT = 0.25
DAILY_LOSS_LIMIT_PCT = 1.0
OVERALL_DRAWDOWN_LIMIT_PCT = 5.0
AGGREGATE_OPEN_RISK_LIMIT_PCT = 0.75
GROSS_LEVERAGE_LIMIT = 2.0
POSITION_LIMIT = 3
DAILY_ENTRY_LIMIT = 6
INSTRUMENT_ENTRY_LIMIT = 2
REQUIRED_FX_PAIRS = (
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
MAX_EVIDENCE_AGE_SECONDS = 30.0
HISTORY_LOOKBACK_DAYS = 400


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _request_id(intent: Any) -> str:
    value = _get(intent, "request_id") or _get(intent, "order_id")
    return str(value or "").strip()


def broker_correlation_key(request_id: str) -> str:
    """A stable MT5 comment token (<=31 chars), safe to persist and reconcile."""
    return "NQ-" + hashlib.sha256(request_id.encode("utf-8")).hexdigest()[:26]


@dataclass(frozen=True)
class PortfolioSnapshot:
    captured_at_utc: datetime
    account_fingerprint: str
    account_currency: str
    balance: float
    equity: float
    positions: tuple[Any, ...]
    pending_orders: tuple[Any, ...]
    historical_orders: tuple[Any, ...]
    deals: tuple[Any, ...]
    symbols: dict[str, dict[str, Any]]
    pair_to_symbol: dict[str, str]
    validation_errors: tuple[str, ...]
    history_complete_from_utc: datetime

    @property
    def valid(self) -> bool:
        return not self.validation_errors


class LivePortfolioRiskAuthority:
    """Fail-closed LiveEngine risk provider and callback target.

    ``read_adapter`` must be a currently connected native MT5 read adapter.
    ``risk_engine`` supplies the already-restored EAT baseline; missing anchors
    deny entries. ``authorization`` is process-local and must report the exact
    observed identity as approved. No credentials or account switching occur.
    """

    def __init__(
        self,
        *,
        read_adapter: Any,
        risk_engine: Any,
        authorization: Any,
        mandate_digest: str,
        ledger_path: str | Path,
        clock: Any = None,
        market_controls: Any = None,
        test_only_market_controls: bool = False,
        peak_equity_provider: Callable[[], float] | None = None,
    ) -> None:
        self.read_adapter = read_adapter
        self.risk_engine = risk_engine
        self.authorization = authorization
        self.mandate_digest = str(mandate_digest or "")
        self.ledger = DurableEntryCounter(ledger_path)
        self.clock = clock or (lambda: datetime.now(UTC))
        # Production supplies no approved session/news/volatility/concentration
        # rules. Keeping this absent is an explicit deny, not a default allow.
        # Only deterministic integration fixtures may inject those booleans;
        # production cannot enable them via profile/config or environment.
        if market_controls is not None and not test_only_market_controls:
            raise ValueError(
                "market-control overrides are test-only; approved policy inputs are unavailable"
            )
        self.market_controls = market_controls
        self._peak_equity_provider = peak_equity_provider
        self._lock = threading.RLock()
        self._last_snapshot: PortfolioSnapshot | None = None
        self._history_cache: tuple[str, float, tuple[Any, ...], tuple[Any, ...]] | None = None
        self._history_cache_seconds = 5.0
        self._last_reconciliation: dict[str, Any] = {"status": "NOT_RUN"}
        self._last_denial: tuple[str, ...] = ("not_evaluated",)

    @property
    def status(self) -> dict[str, Any]:
        snap = self._last_snapshot
        return {
            "state": "DENY_ALL" if self.market_controls is None else "EVIDENCE_GATED",
            "last_snapshot_utc": snap.captured_at_utc.isoformat() if snap else None,
            "account_fingerprint_present": bool(snap and snap.account_fingerprint),
            "last_validation_errors": list(snap.validation_errors) if snap else ["no_snapshot"],
            "last_denial_reasons": list(self._last_denial),
            "last_reconciliation": dict(self._last_reconciliation),
            "live_mutations_enabled": False,
        }

    def _diagnostic_check(self, operation_names: tuple[str, ...]) -> list[str]:
        diagnostics = getattr(self.read_adapter, "diagnostics_summary", None)
        if not callable(diagnostics):
            return []
        try:
            data = diagnostics()
            calls = data.get("last_calls", {})
        except Exception:
            return ["adapter_diagnostics_unavailable"]
        errors = []
        for operation in operation_names:
            row = calls.get(operation)
            if not row:
                errors.append(f"missing_read_diagnostic:{operation}")
            elif row.get("status") != "SUCCESS":
                errors.append(f"broker_read_failed:{operation}")
        return errors

    def read_snapshot(self, required_symbols: tuple[str, ...] = ()) -> PortfolioSnapshot:
        now = self.clock()
        if now.tzinfo is None:
            raise RuntimeError("risk clock must return aware UTC timestamp")
        now = now.astimezone(UTC)
        errors: list[str] = []
        required = (
            "get_account_snapshot",
            "get_terminal_state",
            "get_all_positions",
            "get_pending_orders_snapshot",
            "get_history_orders",
            "get_history_deals",
            "get_symbol_snapshot",
            "get_symbol_catalog",
            "order_calc_profit_snapshot",
        )
        missing = [
            name for name in required if not callable(getattr(self.read_adapter, name, None))
        ]
        if missing:
            raise RuntimeError("read adapter incomplete: " + ",".join(missing))

        account = self.read_adapter.get_account_snapshot()
        terminal = self.read_adapter.get_terminal_state()
        if not bool(_get(account, "available", False)):
            errors.append("account_snapshot_unavailable")
        if not isinstance(terminal, dict) or not bool(terminal.get("available")):
            errors.append("terminal_identity_unavailable")
        if not isinstance(terminal, dict) or not bool(terminal.get("connected")):
            errors.append("terminal_disconnected")
        identity = account_fingerprint(
            account={
                "login": _get(account, "login"),
                "server": _get(account, "server"),
                "trade_mode": _get(account, "trade_mode"),
                "currency": _get(account, "currency"),
                "company": _get(account, "company"),
            },
            terminal=terminal if isinstance(terminal, dict) else {},
        )
        if not identity:
            errors.append("account_fingerprint_invalid")
        if identity:
            try:
                self.authorization.observe_account(identity)
            except Exception:
                errors.append("authorization_identity_observation_failed")
            is_approved = getattr(self.authorization, "is_account_approved", None)
            if not callable(is_approved) or not is_approved(identity):
                errors.append("account_identity_not_locally_approved")
        currency = str(_get(account, "currency", "") or "").upper()
        balance, equity = _float(_get(account, "balance")), _float(_get(account, "equity"))
        if not currency:
            errors.append("account_currency_missing")
        if balance is None or balance <= 0:
            errors.append("account_balance_missing_or_invalid")
        if equity is None or equity <= 0:
            errors.append("account_equity_missing_or_invalid")

        positions = self.read_adapter.get_all_positions()
        pending = self.read_adapter.get_pending_orders_snapshot()
        if positions is None or pending is None:
            errors.append("position_or_pending_query_failed")
            positions, pending = positions or (), pending or ()
        if any(not bool(_get(row, "available", False)) for row in (*positions, *pending)):
            errors.append("position_or_pending_row_invalid")

        history_start = now - timedelta(days=HISTORY_LOOKBACK_DAYS)
        cache = self._history_cache
        if (
            identity
            and cache
            and cache[0] == identity
            and time.monotonic() - cache[1] <= self._history_cache_seconds
        ):
            history_orders, deals = cache[2], cache[3]
        else:
            history_orders = self.read_adapter.get_history_orders(
                from_utc=history_start, to_utc=now
            )
            deals = self.read_adapter.get_history_deals(from_utc=history_start, to_utc=now)
            if history_orders is None or deals is None:
                errors.append("history_query_failed")
                history_orders, deals = history_orders or (), deals or ()
            elif identity:
                self._history_cache = (
                    identity,
                    time.monotonic(),
                    tuple(history_orders),
                    tuple(deals),
                )
        errors.extend(
            self._diagnostic_check(
                (
                    "account_info",
                    "terminal_info",
                    "positions_get",
                    "orders_get",
                    "history_orders_get",
                    "history_deals_get",
                )
            )
        )

        catalog = self.read_adapter.get_symbol_catalog()
        if catalog is None:
            errors.append("symbol_catalog_unavailable")
            catalog = ()
        if not catalog:
            errors.append("symbol_catalog_empty")
        pair_to_symbol: dict[str, str] = {}
        for pair in REQUIRED_FX_PAIRS:
            base, quote = pair[:3], pair[3:]
            candidates = [
                row
                for row in catalog
                if str(_get(row, "currency_base", "") or "").upper() == base
                and str(_get(row, "currency_profit", "") or "").upper() == quote
                and str(_get(row, "name", "") or "").strip()
            ]
            exact = [row for row in candidates if str(_get(row, "name", "")).upper() == pair]
            selected = (
                exact[0] if len(exact) == 1 else candidates[0] if len(candidates) == 1 else None
            )
            if selected is None:
                errors.append(f"symbol_mapping_unavailable_or_ambiguous:{pair}")
            else:
                pair_to_symbol[pair] = str(_get(selected, "name"))
        requested_symbols = set(pair_to_symbol.values())
        requested_symbols.update(str(_get(row, "symbol", "")) for row in (*positions, *pending))
        requested_symbols.update(required_symbols)
        symbols: dict[str, dict[str, Any]] = {}
        for name in requested_symbols:
            if not name:
                errors.append("position_symbol_missing")
                continue
            try:
                snap = self.read_adapter.get_symbol_snapshot(name)
            except Exception:
                errors.append(f"symbol_snapshot_failed:{name}")
                continue
            spec = dict(_get(snap, "spec", {}) or {})
            tick = dict(_get(snap, "tick", {}) or {})
            tick_time = _get(snap, "captured_at")
            tick_text = tick.get("time_utc") or tick.get("market_time_utc")
            if isinstance(tick_text, str):
                try:
                    tick_time = datetime.fromisoformat(tick_text.replace("Z", "+00:00"))
                except ValueError:
                    tick_time = None
            if not bool(_get(snap, "available", False)) or not spec or not tick:
                errors.append(f"symbol_or_tick_unavailable:{name}")
            if tick_time is None or not isinstance(tick_time, datetime) or tick_time.tzinfo is None:
                errors.append(f"tick_timestamp_missing:{name}")
                age = None
            else:
                age = (now - tick_time.astimezone(UTC)).total_seconds()
                if age < -2.0 or age > MAX_EVIDENCE_AGE_SECONDS:
                    errors.append(f"stale_tick:{name}")
            bid, ask = _float(tick.get("bid")), _float(tick.get("ask"))
            if bid is None or ask is None or bid <= 0 or ask < bid:
                errors.append(f"invalid_quote:{name}")
            row = {
                "spec": spec,
                "tick": tick,
                "age_seconds": age,
                "captured_at_utc": now.isoformat(),
            }
            symbols[name] = row
        errors.extend(self._diagnostic_check(("symbols_get", "symbol_info", "symbol_info_tick")))

        snapshot = PortfolioSnapshot(
            captured_at_utc=now,
            account_fingerprint=identity or "",
            account_currency=currency,
            balance=balance or 0.0,
            equity=equity or 0.0,
            positions=tuple(positions or ()),
            pending_orders=tuple(pending or ()),
            historical_orders=tuple(history_orders or ()),
            deals=tuple(deals or ()),
            symbols=symbols,
            pair_to_symbol=pair_to_symbol,
            validation_errors=tuple(dict.fromkeys(errors)),
            history_complete_from_utc=history_start,
        )
        self._last_snapshot = snapshot
        if snapshot.valid:
            self._last_reconciliation = self.reconcile(snapshot)
        return snapshot

    @staticmethod
    def _currency_graph(symbols: dict[str, dict[str, Any]]) -> dict[str, list[tuple[str, float]]]:
        graph: dict[str, list[tuple[str, float]]] = {}
        for row in symbols.values():
            spec, tick = row["spec"], row["tick"]
            base = str(spec.get("currency_base", "") or "").upper()
            quote = str(spec.get("currency_profit", "") or "").upper()
            bid, ask = _float(tick.get("bid")), _float(tick.get("ask"))
            if not base or not quote or bid is None or ask is None or bid <= 0 or ask <= 0:
                continue
            # Conservative side-specific conversion rates.
            graph.setdefault(base, []).append((quote, bid))
            graph.setdefault(quote, []).append((base, 1.0 / ask))
        return graph

    @staticmethod
    def _convert(
        amount: float, source: str, target: str, graph: dict[str, list[tuple[str, float]]]
    ) -> float | None:
        if source == target:
            return amount
        queue: list[tuple[str, float]] = [(source, amount)]
        seen = {source}
        while queue:
            current, value = queue.pop(0)
            for next_currency, rate in graph.get(current, []):
                if next_currency in seen:
                    continue
                converted = value * rate
                if next_currency == target:
                    return converted if math.isfinite(converted) else None
                seen.add(next_currency)
                queue.append((next_currency, converted))
        return None

    def _stop_risk(
        self,
        snapshot: PortfolioSnapshot,
        symbol: str,
        side: int,
        volume: float,
        entry: float,
        stop: float,
    ) -> float | None:
        calc = self.read_adapter.order_calc_profit_snapshot(symbol, side, volume, entry, stop)
        if not bool(_get(calc, "available", False)):
            return None
        value = _float(_get(calc, "value"))
        return abs(value) if value is not None else None

    def _position_risk(
        self, snapshot: PortfolioSnapshot, row: Any, *, pending: bool = False
    ) -> PositionRisk:
        symbol = str(_get(row, "symbol", "") or "")
        volume = _float(_get(row, "volume", _get(row, "volume_current")))
        entry = _float(_get(row, "price_open"))
        stop = _float(_get(row, "sl"))
        raw_side = int(_get(row, "type", -1))
        side = (
            (0 if raw_side in (0, 2, 4, 6) else 1 if raw_side in (1, 3, 5, 7) else -1)
            if pending
            else raw_side
        )
        spec_row = snapshot.symbols.get(symbol, {})
        spec = spec_row.get("spec", {})
        tick = spec_row.get("tick", {})
        base = str(spec.get("currency_base", "") or "").upper()
        quote = str(spec.get("currency_profit", "") or "").upper()
        contract = _float(spec.get("trade_contract_size"))
        price = _float(tick.get("bid"))
        graph = self._currency_graph(snapshot.symbols)
        gross = None
        exposures: dict[str, float] = {}
        protected = bool(
            stop and stop > 0 and volume and volume > 0 and entry and entry > 0 and side in (0, 1)
        )
        if protected and contract and price and base and quote:
            base_value = contract * volume
            quote_value = base_value * price
            gross = self._convert(base_value, base, snapshot.account_currency, graph)
            if gross is None:
                gross = self._convert(quote_value, quote, snapshot.account_currency, graph)
            direction = 1.0 if side == 0 else -1.0
            exposures[base] = direction * base_value
            exposures[quote] = -direction * quote_value
        risk = self._stop_risk(snapshot, symbol, side, volume, entry, stop) if protected else None
        return PositionRisk(
            symbol=symbol,
            risk_account_currency=risk,
            gross_notional_account_currency=gross,
            currency_exposure=exposures,
            protected=protected,
        )

    def _baseline_and_drawdown(
        self, now: datetime, equity: float
    ) -> tuple[float | None, float | None, float | None]:
        breakers = getattr(self.risk_engine, "breakers", None)
        baseline = getattr(breakers, "_day_start_equity", None)
        day = getattr(breakers, "_day", None)
        current_day = eat_day(now)
        baseline = _float(baseline) if day == current_day else None
        daily_loss = ((baseline - equity) / baseline * 100.0) if baseline and baseline > 0 else None
        peak = None
        if self._peak_equity_provider is not None:
            peak = _float(self._peak_equity_provider())
        drawdown = ((peak - equity) / peak * 100.0) if peak and peak > 0 else None
        return baseline, daily_loss, drawdown

    def evaluate_entry(
        self, intent: Any, volume: float, _reservation_request_id: str | None = None
    ) -> RiskDecision:
        with self._lock:
            return self._evaluate_entry_locked(
                intent=intent, volume=volume, _reservation_request_id=_reservation_request_id
            )

    def _evaluate_entry_locked(
        self, *, intent: Any, volume: float, _reservation_request_id: str | None = None
    ) -> RiskDecision:
        request_id = _request_id(intent)
        if not request_id:
            return self._deny("request_id_missing")
        try:
            proposed_symbol = str(_get(intent, "symbol", "") or "")
            snapshot = self.read_snapshot((proposed_symbol,) if proposed_symbol else ())
            if snapshot.validation_errors:
                return self._deny(*snapshot.validation_errors)
            expected_fingerprint = self._current_approved_fingerprint()
            if not expected_fingerprint or snapshot.account_fingerprint != expected_fingerprint:
                return self._deny("account_fingerprint_not_approved_or_changed")
            symbol = str(_get(intent, "symbol", "") or "")
            if symbol not in snapshot.symbols:
                return self._deny("proposed_symbol_evidence_unavailable")
            side = (
                0
                if "BUY"
                in str(
                    _get(
                        _get(intent, "order_type", _get(intent, "action", "")),
                        "value",
                        _get(intent, "order_type", _get(intent, "action", "")),
                    )
                ).upper()
                else 1
            )
            entry = _float(_get(intent, "price", _get(intent, "proposed_entry")))
            stop = _float(_get(intent, "stop_loss", _get(intent, "sl")))
            if entry is None or stop is None or stop <= 0:
                return self._deny("proposed_entry_or_protective_stop_missing")
            proposed_risk = self._stop_risk(snapshot, symbol, side, float(volume), entry, stop)
            if proposed_risk is None:
                return self._deny("broker_stop_risk_calculation_unavailable")
            spec = snapshot.symbols[symbol]["spec"]
            tick = snapshot.symbols[symbol]["tick"]
            base = str(spec.get("currency_base", "") or "").upper()
            quote = str(spec.get("currency_profit", "") or "").upper()
            contract = _float(spec.get("trade_contract_size"))
            mid = (
                (_float(tick.get("bid")) + _float(tick.get("ask"))) / 2
                if _float(tick.get("bid")) and _float(tick.get("ask"))
                else None
            )
            notional = None
            if base and contract and contract > 0:
                notional = self._convert(
                    contract * float(volume),
                    base,
                    snapshot.account_currency,
                    self._currency_graph(snapshot.symbols),
                )
                if notional is None and quote and mid:
                    notional = self._convert(
                        contract * float(volume) * mid,
                        quote,
                        snapshot.account_currency,
                        self._currency_graph(snapshot.symbols),
                    )
            proposed_risk_pct = (
                proposed_risk / snapshot.equity * 100.0 if snapshot.equity > 0 else None
            )
            if notional is None:
                return self._deny("account_currency_conversion_unavailable")
            positions = tuple(self._position_risk(snapshot, row) for row in snapshot.positions)
            positions += tuple(
                self._position_risk(snapshot, row, pending=True) for row in snapshot.pending_orders
            )
            unresolved = self.ledger.unresolved(snapshot.account_fingerprint)
            blocking_unresolved = [
                row for row in unresolved if row["request_id"] != _reservation_request_id
            ]
            if blocking_unresolved:
                return self._deny("unresolved_entry_reservations_require_history_reconciliation")
            if self._last_reconciliation.get("status") == "INCONSISTENCIES_FOUND":
                return self._deny("broker_history_reconciliation_inconsistency")
            eat_date = eat_day(snapshot.captured_at_utc)
            accepted_today, accepted_symbol = self.ledger.counts(
                snapshot.account_fingerprint, eat_date, symbol
            )
            if _reservation_request_id:
                context = self.ledger.request_context(_reservation_request_id)
                if (
                    context
                    and context["account_id"] == snapshot.account_fingerprint
                    and context["eat_day"] == eat_date.isoformat()
                ):
                    accepted_today = max(0, accepted_today - 1)
                    if context["symbol"] == symbol:
                        accepted_symbol = max(0, accepted_symbol - 1)
            baseline, daily_loss, drawdown = self._baseline_and_drawdown(
                snapshot.captured_at_utc, snapshot.equity
            )
            policy = self.market_controls
            # No unapproved numeric spread/volatility or currency threshold is
            # manufactured. Missing event/session providers are vetoes.
            broker_session_ok = bool(policy and policy.get("broker_session_ok") is True)
            news_clear = bool(policy and policy.get("news_clear") is True)
            volatility_clear = bool(policy and policy.get("volatility_clear") is True)
            currency_cap = policy.get("currency_concentration_limit") if policy else None
            pair_tick = snapshot.symbols[symbol]["tick"]
            spread = _float(pair_tick.get("spread_points"))
            if spread is None:
                bid, ask = _float(pair_tick.get("bid")), _float(pair_tick.get("ask"))
                point = _float(snapshot.symbols[symbol]["spec"].get("point"))
                if bid is not None and ask is not None and point is not None and point > 0:
                    spread = (ask - bid) / point
            # The checked-in Dar profile has a zero-point spread cap. Preserve
            # it exactly: any positive spread fails, and no threshold is guessed.
            spread_clear = spread is not None and spread <= 0.0
            evidence = EntryEvidence(
                account_id=snapshot.account_fingerprint,
                eat_day=eat_date,
                equity=snapshot.equity,
                new_symbol=symbol,
                proposed_risk_account_currency=proposed_risk,
                proposed_gross_notional_account_currency=notional,
                proposed_currency_exposure={
                    base: float(volume) * (contract or 0.0),
                    quote: -float(volume) * (contract or 0.0) * (mid or 0.0),
                },
                positions=positions,
                pending_entry_count=0,
                freshness_ok=all(
                    row["age_seconds"] is not None
                    and 0 <= row["age_seconds"] <= MAX_EVIDENCE_AGE_SECONDS
                    for row in snapshot.symbols.values()
                ),
                broker_session_ok=broker_session_ok,
                news_clear=news_clear,
                spread_clear=spread_clear,
                volatility_clear=volatility_clear,
                baseline_equity=baseline,
                daily_loss_pct=daily_loss,
                overall_drawdown_pct=drawdown,
                proposed_risk_pct=proposed_risk_pct,
                limit_risk_per_trade_pct=RISK_PER_TRADE_PCT,
                limit_daily_loss_pct=DAILY_LOSS_LIMIT_PCT,
                limit_overall_drawdown_pct=OVERALL_DRAWDOWN_LIMIT_PCT,
                limit_daily_entries=DAILY_ENTRY_LIMIT,
                limit_symbol_entries=INSTRUMENT_ENTRY_LIMIT,
                limit_positions=POSITION_LIMIT,
                limit_aggregate_risk_pct=AGGREGATE_OPEN_RISK_LIMIT_PCT,
                limit_gross_leverage=GROSS_LEVERAGE_LIMIT,
                currency_concentration_limit=currency_cap,
            )
            result = evaluate_entry(
                evidence, accepted_today=accepted_today, accepted_symbol_today=accepted_symbol
            )
            if not result.allowed:
                self._last_denial = result.reasons
                return result
            self._last_denial = ()
            return result
        except Exception as exc:
            return self._deny("portfolio_evidence_or_evaluation_failed", type(exc).__name__)

    def reserve_entry(self, intent: Any, volume: float, request_id: str) -> bool:
        with self._lock:
            return self._reserve_entry_locked(intent=intent, volume=volume, request_id=request_id)

    def _reserve_entry_locked(self, *, intent: Any, volume: float, request_id: str) -> bool:
        # Fresh validation immediately before reservation; no stale allow token.
        decision = self.evaluate_entry(intent=intent, volume=volume)
        if not decision.allowed:
            return False
        now = self.clock()
        if now.tzinfo is None:
            return False
        now = now.astimezone(UTC)
        account_id = self._last_snapshot.account_fingerprint if self._last_snapshot else ""
        symbol = str(_get(intent, "symbol", "") or "")
        day = eat_day(now)
        reserved, _reason = self.ledger.reserve_entry(
            account_id,
            day,
            symbol,
            request_id,
            now,
            max_daily=DAILY_ENTRY_LIMIT,
            max_per_symbol=INSTRUMENT_ENTRY_LIMIT,
            correlation_key=broker_correlation_key(request_id),
        )
        if not reserved:
            return False
        # Revalidate identity/market/portfolio after reserving. A local pre-submit
        # release is safe here because no mutation boundary has been crossed.
        recheck = self.evaluate_entry(
            intent=intent, volume=volume, _reservation_request_id=request_id
        )
        if not recheck.allowed:
            self.ledger.release_definitively_rejected(account_id, request_id)
            return False
        return True

    def record_result(
        self,
        *,
        intent: Any,
        volume: float,
        accepted: bool,
        broker_ticket: int | None = None,
        outcome_known: bool = False,
        outcome_status: str | None = None,
    ) -> bool:
        request_id = _request_id(intent)
        if not request_id:
            return False
        context = self.ledger.request_context(request_id)
        if not context:
            return False
        account_id = context["account_id"]
        day = datetime.fromisoformat(context["eat_day"]).date()
        symbol = context["symbol"]
        status = outcome_status or (
            "ACCEPTED" if accepted else ("REJECTED" if outcome_known else "UNKNOWN")
        )
        key = context.get("correlation_key") or broker_correlation_key(request_id)
        now = self.clock()
        if now.tzinfo is None:
            return False
        now = now.astimezone(UTC)
        if status in {"ACCEPTED", "PARTIAL_FILL", "FILLED"}:
            self.ledger.record_accepted(
                account_id,
                day,
                symbol,
                request_id,
                now,
                str(broker_ticket) if broker_ticket else None,
                key,
                requested_volume=float(volume),
            )
            return True
        if status in {"REJECTED", "CANCELLED_NO_FILL"} and outcome_known:
            self.ledger.release_definitively_rejected(account_id, request_id)
            return True
        self.ledger.mark_unknown(account_id, request_id)
        return True

    def release_entry(
        self, *, intent: Any, request_id: str | None = None, outcome_status: str = "NOT_SUBMITTED"
    ) -> bool:
        if outcome_status != "NOT_SUBMITTED":
            return False
        resolved = request_id or _request_id(intent)
        context = self.ledger.request_context(resolved) if resolved else None
        return bool(
            context and self.ledger.release_definitively_rejected(context["account_id"], resolved)
        )

    def reconcile(self, snapshot: PortfolioSnapshot | None = None) -> dict[str, Any]:
        snapshot = snapshot or self._last_snapshot
        if snapshot is None or not snapshot.valid:
            return {"status": "BLOCKED", "reason": "valid_snapshot_required"}
        from nexus_scalp.adapters.mt5.providers import broker_epoch_to_utc

        orders: list[dict[str, Any]] = []
        deals: list[dict[str, Any]] = []
        for raw in snapshot.historical_orders:
            epoch = _get(raw, "time_done") or _get(raw, "time_setup")
            stamp = broker_epoch_to_utc(epoch) if epoch else None
            orders.append(
                {
                    "ticket": _get(raw, "ticket"),
                    "symbol": _get(raw, "symbol"),
                    "type": _get(raw, "type"),
                    "state": _get(raw, "state"),
                    "comment": _get(raw, "comment"),
                    "volume_initial": _get(raw, "volume_initial"),
                    "volume_current": _get(raw, "volume_current"),
                    "time_setup": _get(raw, "time_setup"),
                    "time_done": _get(raw, "time_done"),
                    "accepted_at": stamp,
                }
            )
        for raw in snapshot.deals:
            epoch = _get(raw, "time_msc") or _get(raw, "time")
            if epoch and float(epoch) > 10**11:
                epoch = float(epoch) / 1000.0
            event_at = broker_epoch_to_utc(epoch) if epoch else None
            deals.append(
                {
                    "ticket": _get(raw, "ticket"),
                    "order": _get(raw, "order"),
                    "position_id": _get(raw, "position_id"),
                    "symbol": _get(raw, "symbol"),
                    "entry": _get(raw, "entry"),
                    "volume": _get(raw, "volume"),
                    "time": _get(raw, "time"),
                    "comment": _get(raw, "comment"),
                    "event_at": event_at.isoformat() if event_at else None,
                }
            )
        result = self.ledger.reconcile_broker_records(
            snapshot.account_fingerprint, orders, deals, snapshot.captured_at_utc
        )
        result["from_utc"] = snapshot.history_complete_from_utc.isoformat()
        result["history_complete"] = True
        self._last_reconciliation = result
        return result

    def _current_approved_fingerprint(self) -> str | None:
        snapshot = self._last_snapshot
        if snapshot is None:
            return None
        is_approved = getattr(self.authorization, "is_account_approved", None)
        return (
            snapshot.account_fingerprint
            if callable(is_approved) and is_approved(snapshot.account_fingerprint)
            else None
        )

    def _deny(self, *reasons: str) -> RiskDecision:
        normalized = tuple(dict.fromkeys(str(reason) for reason in reasons if reason)) or (
            "risk_denied",
        )
        self._last_denial = normalized
        return RiskDecision(False, normalized)
