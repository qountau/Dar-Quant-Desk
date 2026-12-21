from datetime import UTC, date, datetime

from nexus_scalp.risk.portfolio_guard import (
    DurableEntryCounter,
    EntryEvidence,
    PositionRisk,
    eat_day,
    evaluate_entry,
)


def evidence(**updates):
    values = dict(
        account_id="acct-1",
        eat_day=date(2026, 12, 13),
        equity=10_000.0,
        new_symbol="EURUSD",
        proposed_risk_account_currency=20.0,
        proposed_gross_notional_account_currency=5_000.0,
        proposed_currency_exposure={"EUR": 5_000.0, "USD": -5_000.0},
        positions=(),
        pending_entry_count=0,
        freshness_ok=True,
        broker_session_ok=True,
        news_clear=True,
        spread_clear=True,
        volatility_clear=True,
        baseline_equity=10_000.0,
        daily_loss_pct=0.0,
        overall_drawdown_pct=0.0,
        proposed_risk_pct=0.2,
        currency_concentration_limit=1.0,
    )
    values.update(updates)
    return EntryEvidence(**values)


def test_clean_entry_passes_and_reports_currency_exposure():
    result = evaluate_entry(evidence(), accepted_today=0, accepted_symbol_today=0)
    assert result.allowed
    assert result.gross_leverage == 0.5
    assert result.currency_exposure == {"EUR": 5_000.0, "USD": -5_000.0}


def test_unknown_market_inputs_and_limits_fail_closed():
    result = evaluate_entry(
        evidence(
            news_clear=False,
            spread_clear=False,
            volatility_clear=False,
            currency_concentration_limit=None,
            baseline_equity=None,
        ),
        accepted_today=0,
        accepted_symbol_today=0,
    )
    assert not result.allowed
    assert "news_calendar_blocked_or_unavailable" in result.reasons
    assert "spread_limit_missing_or_exceeded" in result.reasons
    assert "volatility_limit_missing_or_exceeded" in result.reasons
    assert "currency_concentration_limit_unapproved" in result.reasons
    assert "daily_equity_baseline_unavailable" in result.reasons


def test_non_finite_account_and_currency_evidence_fails_closed():
    result = evaluate_entry(
        evidence(equity=float("nan"), proposed_currency_exposure={"EUR": float("inf")}),
        accepted_today=0,
        accepted_symbol_today=0,
    )
    assert not result.allowed
    assert "invalid_equity" in result.reasons
    assert "currency_exposure_unknown" in result.reasons


def test_aggregate_limits_unprotected_positions_and_entry_caps():
    p = PositionRisk("GBPUSD", 60.0, 16_000.0, {"GBP": 16_000.0}, protected=False)
    result = evaluate_entry(
        evidence(
            positions=(p,),
            limit_aggregate_risk_pct=0.75,
            limit_gross_leverage=2.0,
            limit_positions=1,
        ),
        accepted_today=30,
        accepted_symbol_today=20,
    )
    assert not result.allowed
    for reason in (
        "unprotected_or_unmanaged_position",
        "maximum_positions_reached",
        "daily_accepted_entry_limit_reached",
        "symbol_daily_accepted_entry_limit_reached",
        "aggregate_open_risk_limit_exceeded",
        "gross_effective_leverage_limit_exceeded",
    ):
        assert reason in result.reasons


def test_counter_is_durable_idempotent_and_symbol_scoped(tmp_path):
    path = tmp_path / "entries.sqlite"
    counter = DurableEntryCounter(path)
    accepted_at = datetime(2026, 12, 13, 9, tzinfo=UTC)
    assert counter.record_accepted("acct", date(2026, 12, 13), "EURUSD", "r1", accepted_at)
    assert not counter.record_accepted("acct", date(2026, 12, 13), "GBPUSD", "r1", accepted_at)
    reopened = DurableEntryCounter(path)
    assert reopened.counts("acct", date(2026, 12, 13), "EURUSD") == (1, 1)
    reopened.reconcile_history("acct", [(date(2026, 12, 13), "GBPUSD", "broker-2", accepted_at)])
    assert reopened.counts("acct", date(2026, 12, 13), "EURUSD") == (2, 1)
    assert reopened.counts("acct", date(2026, 12, 13), "GBPUSD") == (2, 1)


def test_entry_reservation_enforces_caps_atomically_and_unknown_survives_restart(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    ledger = DurableEntryCounter(tmp_path / "reserved.sqlite")
    day = date(2026, 12, 13)
    now = datetime(2026, 12, 13, 9, tzinfo=UTC)

    def reserve(index):
        return ledger.reserve_entry(
            "acct", day, "EURUSD", f"r-{index}", now, max_daily=6, max_per_symbol=2
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(8)))
    assert sum(1 for allowed, _ in results if allowed) == 2  # symbol cap is stricter
    allowed_request = next(f"r-{i}" for i, result in enumerate(results) if result[0])
    assert ledger.counts("acct", day, "EURUSD") == (2, 2)
    assert ledger.mark_unknown("acct", allowed_request)
    reopened = DurableEntryCounter(tmp_path / "reserved.sqlite")
    assert reopened.counts("acct", day, "EURUSD") == (2, 2)
    assert not reopened.reserve_entry("acct", day, "EURUSD", allowed_request, now)[0]
    assert reopened.record_accepted("acct", day, "EURUSD", allowed_request, now, "ticket-1")
    assert reopened.counts("acct", day, "EURUSD") == (2, 2)


def test_rejected_order_releases_only_its_reservation(tmp_path):
    ledger = DurableEntryCounter(tmp_path / "rejected.sqlite")
    day = date(2026, 12, 13)
    now = datetime(2026, 12, 13, 9, tzinfo=UTC)
    assert ledger.reserve_entry("acct", day, "EURUSD", "r1", now)[0]
    assert ledger.release_definitively_rejected("acct", "r1")
    assert ledger.counts("acct", day, "EURUSD") == (0, 0)


def test_eat_calendar_date_requires_aware_timestamp():
    assert eat_day(datetime(2026, 12, 12, 22, 0, tzinfo=UTC)) == date(2026, 12, 13)
    try:
        eat_day(datetime(2026, 12, 13))
    except ValueError as exc:
        assert "timezone-aware" in str(exc)
    else:
        raise AssertionError("naive timestamps must be rejected")
