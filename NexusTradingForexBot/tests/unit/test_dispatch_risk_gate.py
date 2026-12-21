from types import SimpleNamespace

from nexus_scalp.execution.lifecycle.dispatch import DispatchEngine
from nexus_scalp.risk.portfolio_guard import RiskDecision


def test_final_hook_allows_only_authoritative_allow():
    om = SimpleNamespace(
        entry_risk_decider=lambda **_: RiskDecision(True, ()),
        entry_risk_result=lambda **_: True,
        release_entry_risk=lambda **_: True,
        reserve_entry_risk=lambda **_: True,
    )
    intent = SimpleNamespace(request_id="risk-gate-test")
    assert DispatchEngine(om)._final_entry_risk_check(intent, 0.1)

    om.entry_risk_decider = lambda **_: RiskDecision(False, ("unknown_snapshot",))
    assert not DispatchEngine(om)._final_entry_risk_check(intent, 0.1)


def test_final_hook_fails_closed_on_provider_error():
    def unavailable(**_):
        raise RuntimeError("broker data unavailable")

    om = SimpleNamespace(
        entry_risk_decider=unavailable,
        entry_risk_result=lambda **_: True,
        release_entry_risk=lambda **_: True,
        reserve_entry_risk=lambda **_: True,
    )
    assert not DispatchEngine(om)._final_entry_risk_check(
        SimpleNamespace(request_id="risk-gate-test"), 0.1
    )


def test_no_provider_preserves_non_mandate_composition():
    om = SimpleNamespace(entry_risk_decider=None)
    assert DispatchEngine(om)._final_entry_risk_check(object(), 0.1)


def test_authority_without_outcome_store_is_denied_before_submission():
    om = SimpleNamespace(
        entry_risk_decider=lambda **_: RiskDecision(True, ()),
        entry_risk_result=None,
        release_entry_risk=lambda **_: True,
        reserve_entry_risk=lambda **_: True,
    )
    assert not DispatchEngine(om)._final_entry_risk_check(
        SimpleNamespace(request_id="risk-gate-test"), 0.1
    )
