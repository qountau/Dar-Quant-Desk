from collections import namedtuple
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from nexus_scalp.execution.local_authorization import (
    account_fingerprint as authorization_fingerprint,
)
from tools.mt5_local_bridge.evidence import (
    REQUIRED_PAIRS,
    ReadOnlyEvidenceCollector,
    ReadOnlyEvidenceStore,
    resolve_pair_symbols,
)

Terminal = namedtuple("Terminal", "connected trade_allowed company path data_path")
Account = namedtuple(
    "Account",
    "login server company currency trade_mode balance equity margin_free margin margin_level leverage trade_allowed trade_expert",
)
Symbol = namedtuple("Symbol", "name currency_base currency_profit trade_mode")
Spec = namedtuple(
    "Spec",
    "name currency_base currency_profit currency_margin digits point trade_tick_size trade_tick_value trade_contract_size volume_min volume_max volume_step trade_mode trade_exemode filling_mode trade_stops_level trade_freeze_level visible path description",
)
Tick = namedtuple("Tick", "time time_msc bid ask last volume volume_real flags")
Position = namedtuple(
    "Position",
    "ticket symbol type magic identifier time time_msc volume price_open price_current sl tp profit swap",
)
Record = namedtuple(
    "Record", "ticket order deal time time_msc symbol volume price profit commission swap"
)
Rate = namedtuple("Rate", "time open high low close tick_volume spread real_volume")
Session = namedtuple("Session", "from_ to")


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    ACCOUNT_TRADE_MODE_CONTEST = 1
    ACCOUNT_TRADE_MODE_REAL = 2
    COPY_TICKS_ALL = 0
    TIMEFRAME_M1 = 1
    TIMEFRAME_M5 = 5
    TIMEFRAME_M15 = 15
    TIMEFRAME_H1 = 60

    def __init__(self):
        self.ts = int(datetime.now(UTC).timestamp())
        self._symbols = [
            Symbol("EURUSD", "EUR", "USD", 4),
            Symbol("GBPUSD.a", "GBP", "USD", 4),
            Symbol("USDJPY-x", "USD", "JPY", 4),
            Symbol("USDJPY.z", "USD", "JPY", 4),
        ]

    def terminal_info(self):
        return Terminal(True, True, "Demo Broker", "C:/MT5/terminal64.exe", "C:/MT5/data")

    def account_info(self):
        return Account(
            123456789,
            "Broker-Demo",
            "Demo Broker",
            "USD",
            0,
            1000.0,
            1005.0,
            900.0,
            100.0,
            1005.0,
            100,
            True,
            True,
        )

    def symbols_get(self):
        return self._symbols

    def symbol_info(self, symbol):
        return Spec(
            symbol,
            "EUR",
            "USD",
            "USD",
            5,
            0.00001,
            0.00001,
            1.0,
            100000.0,
            0.01,
            100.0,
            0.01,
            4,
            2,
            3,
            10,
            5,
            True,
            "Forex\\EURUSD",
            "Euro vs US Dollar",
        )

    def symbol_info_tick(self, symbol):
        return Tick(self.ts, self.ts * 1000, 1.1, 1.1002, 1.1001, 5, 5.0, 3)

    def symbol_info_session_trade(self, symbol, day, index):
        return Session(0, 86400) if index == 0 else None

    def positions_get(self):
        return [
            Position(
                7,
                "EURUSD",
                0,
                55,
                7,
                self.ts,
                self.ts * 1000,
                0.1,
                1.1,
                1.1002,
                1.09,
                1.12,
                2.0,
                0.0,
            )
        ]

    def orders_get(self):
        return []

    def history_orders_get(self, start, end):
        return [Record(17, 17, 0, self.ts, self.ts * 1000, "EURUSD", 0.1, 1.1, 0, 0, 0)]

    def history_deals_get(self, start, end):
        return [Record(0, 17, 18, self.ts, self.ts * 1000, "EURUSD", 0.1, 1.1, 2, -0.1, 0)]

    def copy_ticks_range(self, symbol, start, end, flags):
        return [Tick(self.ts, self.ts * 1000, 1.1, 1.1002, 1.1001, 5, 5.0, 3)]

    def copy_rates_range(self, symbol, timeframe, start, end):
        return [Rate(self.ts, 1.1, 1.2, 1.0, 1.15, 10, 2, 10.0)]


def test_pair_resolution_resolves_unique_alias_and_fails_ambiguous():
    mt5 = FakeMT5()
    result = resolve_pair_symbols(mt5._symbols)
    assert tuple(result) == REQUIRED_PAIRS
    assert result["EURUSD"]["status"] == "RESOLVED_EXACT"
    assert result["GBPUSD"]["status"] == "RESOLVED_ALIAS"
    assert result["USDJPY"]["status"] == "AMBIGUOUS"
    assert result["USDJPY"]["broker_symbol"] is None
    assert result["USDCHF"]["status"] == "UNAVAILABLE"


def test_collector_persists_masked_identity_account_positions_and_histories(tmp_path):
    mt5 = FakeMT5()
    store = ReadOnlyEvidenceStore(tmp_path / "evidence.sqlite3")
    collector = ReadOnlyEvidenceCollector(mt5, store)
    snapshot = collector.collect_snapshot(history_lookback_days=3)
    account = snapshot["account"]
    assert account["account_approval"] == "PENDING_LOCAL_APPROVAL"
    assert account["masked_login"] == "***789"
    assert account["account_fingerprint"] and len(account["account_fingerprint"]) == 64
    expected_fp = authorization_fingerprint(
        account={
            "login": 123456789,
            "server": "Broker-Demo",
            "trade_mode": 0,
            "currency": "USD",
            "company": "Demo Broker",
        },
        terminal={"path": "C:/MT5/terminal64.exe", "company": "Demo Broker"},
    )
    assert account["account_fingerprint"] == expected_fp
    assert account["equity"] == 1005.0
    assert snapshot["positions"][0]["ticket"] == 7
    assert len(snapshot["historical_orders"]) == 1
    assert len(snapshot["deals"]) == 1
    assert snapshot["trading_enabled"] is False
    with store.connect() as db:
        payloads = " ".join(
            row[0] for row in db.execute("SELECT payload_json FROM evidence_records")
        )
    assert "123456789" not in payloads
    assert not hasattr(mt5, "order_send")


def test_native_numpy_structured_history_records_are_supported(tmp_path):
    class NumpyHistory(FakeMT5):
        def copy_ticks_range(self, symbol, start, end, flags):
            return np.array(
                [(self.ts, self.ts * 1000, 1.1, 1.1002, 1.1001, 5.0, 5.0, 3)],
                dtype=[
                    ("time", "i8"),
                    ("time_msc", "i8"),
                    ("bid", "f8"),
                    ("ask", "f8"),
                    ("last", "f8"),
                    ("volume", "f8"),
                    ("volume_real", "f8"),
                    ("flags", "i8"),
                ],
            )

        def copy_rates_range(self, symbol, timeframe, start, end):
            return np.array(
                [(self.ts, 1.1, 1.2, 1.0, 1.15, 10, 2, 10.0)],
                dtype=[
                    ("time", "i8"),
                    ("open", "f8"),
                    ("high", "f8"),
                    ("low", "f8"),
                    ("close", "f8"),
                    ("tick_volume", "i8"),
                    ("spread", "i8"),
                    ("real_volume", "f8"),
                ],
            )

    collector = ReadOnlyEvidenceCollector(
        NumpyHistory(), ReadOnlyEvidenceStore(tmp_path / "numpy-history.sqlite3")
    )
    collector.collect_snapshot(history_lookback_days=None)
    end = datetime.now(UTC)
    summary = collector.download_history(
        "EURUSD", end - timedelta(minutes=2), end, timeframes=("M1",), ticks=True
    )
    assert summary["ticks"] == 1
    assert summary["bars"]["M1"] == 1


def test_failed_broker_collection_is_not_interpreted_as_empty_account(tmp_path):
    class Failed(FakeMT5):
        def positions_get(self):
            return None

    collector = ReadOnlyEvidenceCollector(
        Failed(), ReadOnlyEvidenceStore(tmp_path / "failed.sqlite3")
    )
    with pytest.raises(RuntimeError, match="null is not an empty result"):
        collector.collect_snapshot(history_lookback_days=None)


def test_incremental_history_stores_real_ticks_and_quality_labeled_bars(tmp_path):
    mt5 = FakeMT5()
    collector = ReadOnlyEvidenceCollector(mt5, ReadOnlyEvidenceStore(tmp_path / "history.sqlite3"))
    collector.collect_snapshot(history_lookback_days=None)
    end = datetime.now(UTC)
    start = end - timedelta(minutes=2)
    summary = collector.download_history("EURUSD", start, end, timeframes=("M1",), ticks=True)
    assert summary["ticks"] == 1
    assert summary["bars"]["M1"] == 1
    fingerprint = collector.last_snapshot["account"]["account_fingerprint"]
    assert collector.store.coverage(fingerprint, "tick", "EURUSD")["records"] == 1
    resumed = collector.download_history("EURUSD", start, end, timeframes=("M1",), ticks=True)
    assert resumed["skipped_completed_windows"] == 2
    assert resumed["ticks"] == 0 and resumed["bars"]["M1"] == 0
    assert collector.store.coverage(fingerprint, "tick", "EURUSD")["records"] == 1
    assert collector.store.coverage(fingerprint, "bar", "EURUSD")["records"] == 1
