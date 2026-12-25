"""Adapter construction for commissioning stages.

AUTHENTIC path (Windows): production ``DirectMT5Adapter`` attached to the
ALREADY RUNNING, ALREADY LOGGED-IN MT5 terminal session. NO account number,
password, or server is read, stored, or asked for -- ``connect()`` calls
``mt5.initialize()`` without credentials, which attaches to the running
terminal exactly as the production engine does (mt5_adapter.py:340-420).

SELFTEST path (Linux): deterministic ``FixtureBrokerAdapter``, provenance
FIXTURE, explicitly labelled, used only with ``--selftest``.
"""

from __future__ import annotations

import sys
from typing import Any

from commissioning.common import (
    FixtureBrokerAdapter,
    Provenance,
    ReadOnlyBrokerGuard,
    ensure_import_path,
)


def build_guarded_adapter(*, selftest: bool) -> tuple[ReadOnlyBrokerGuard, Provenance]:
    ensure_import_path()
    if selftest:
        fx = FixtureBrokerAdapter()
        fx.connect()
        return ReadOnlyBrokerGuard(fx), Provenance.FIXTURE

    if sys.platform != "win32":
        raise RuntimeError(
            "Authentic MT5 commissioning stages run on Windows only (your MT5 "
            "terminal lives on your Windows computer). On Linux run with "
            "--selftest (FIXTURE provenance, never broker evidence)."
        )
    from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter

    # No account/password/server: attach to the running, logged-in terminal.
    adapter = DirectMT5Adapter(account=None, password=None, server=None)
    return ReadOnlyBrokerGuard(adapter), Provenance.AUTHENTIC_MT5
