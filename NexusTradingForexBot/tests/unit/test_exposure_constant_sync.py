"""Guard: the two engine-wide exposure constants must never drift apart.

`signals/policy.py` and `execution/order_manager.py` each define
MAX_TOTAL_EXPOSURE and the code contract says they MUST be equal (a single
engine-wide exposure gate read from two seams). Mission 4 mandate: interim
value is the stricter of the conflicting values (1), pending owner resolution
of the 1-vs-3 conflict (see RGC-001 addendum). This test asserts the sync and
that the value stays a positive integer; the mandate value itself is verified
behaviourally by tests/unit/test_policy_exposure_limits.py.
"""

from __future__ import annotations

from nexus_scalp.execution.order_manager import MAX_TOTAL_EXPOSURE as OM_VALUE
from nexus_scalp.signals.policy import MAX_TOTAL_EXPOSURE as POLICY_VALUE


def test_exposure_constants_in_sync() -> None:
    assert POLICY_VALUE == OM_VALUE, (
        "MAX_TOTAL_EXPOSURE drift between signals/policy.py and "
        "execution/order_manager.py — engine-wide exposure gate would be "
        "inconsistent between seams"
    )


def test_exposure_constant_is_positive_integer() -> None:
    assert isinstance(OM_VALUE, int)
    assert OM_VALUE >= 1
