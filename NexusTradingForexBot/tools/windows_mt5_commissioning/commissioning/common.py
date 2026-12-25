"""Shared safety core for the Windows MT5 commissioning package.

Owner mandate (2026-12-25, PHASE 1-5):
* These tools exercise the ACTUAL production adapters and runtime seams --
  never a separate simulated trading robot.
* First-stage tests are READ-ONLY: no orders, no position modifications, no
  SL/TP changes, no closes, no account-configuration changes, no LIVE, no
  arming, no digest installation.
* Data provenance is ALWAYS labelled: AUTHENTIC_MT5 / FIXTURE / MOCK /
  HISTORICAL_EXPORT. Offline or fixture results are NEVER presented as
  authentic broker results.
* Account identifiers are redacted from exported reports.

Safety architecture (defense in depth):
1. ``ReadOnlyBrokerGuard`` wraps ANY adapter: only an explicit whitelist of
   read methods is callable; every other callable access raises
   ``MutationBlockedError`` and increments a tripwire counter. The known
   production mutation-method list (``local_authorization._MUTATING_METHODS``)
   is always refused.
2. ``build_safe_config()`` loads the real production config and then FORCES,
   in memory only (never written back to any file): execution mode SHADOW,
   live arming disabled, empty authorization digest, auto_arm false, and an
   EMPTY operator symbol scope so the scanner sees the FULL broker universe
   (never the old fixed pair list).
3. ``assert_environment_safe()`` refuses to run when ``NEXUS_ALLOW_LIVE`` is
   set in the environment.
4. Every stage result carries its provenance label; the report generator
   refuses to summarize FIXTURE/MOCK data as authentic.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------
# Provenance (owner requirement: explicit, never conflated)
# --------------------------------------------------------------------------


class Provenance(StrEnum):
    AUTHENTIC_MT5 = "AUTHENTIC_MT5"          # read from the real terminal
    FIXTURE = "FIXTURE"                      # deterministic offline fixture
    MOCK = "MOCK"                            # mock object (tests only)
    HISTORICAL_EXPORT = "HISTORICAL_EXPORT"  # previously recorded export


AUTHENTIC = Provenance.AUTHENTIC_MT5


# --------------------------------------------------------------------------
# Redaction (owner requirement: redact sensitive identifiers)
# --------------------------------------------------------------------------


def redact_login(login: Any) -> str:
    """Mask the account login: keep only the last two digits."""
    s = str(login or "")
    if len(s) <= 2:
        return "*" * len(s)
    return "*" * (len(s) - 2) + s[-2:]


def redact_server(server: Any) -> str:
    """Partially mask the trade server name."""
    s = str(server or "")
    if not s:
        return ""
    return s[:3] + "***" if len(s) > 3 else "***"


def redact_path(path: Any) -> str:
    """Redact Windows/Linux user-name segments inside filesystem paths."""
    s = str(path or "")
    s = re.sub(r"(?i)([A-Z]:\\Users\\)[^\\/]+", r"\1<user>", s)
    s = re.sub(r"(/home/)[^/]+", r"\1<user>", s)
    s = re.sub(r"(/Users/)[^/]+", r"\1<user>", s)
    return s


def sha256_of(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


# --------------------------------------------------------------------------
# Mutation tripwire + read-only broker guard
# --------------------------------------------------------------------------


class MutationBlockedError(RuntimeError):
    """A broker-mutating (or non-whitelisted) method access was blocked."""


#: The complete production mutation surface (mirror of
#: nexus_scalp.execution.local_authorization._MUTATING_METHODS plus every
#: other write-capable adapter method). ALWAYS refused.
MUTATING_METHODS: frozenset[str] = frozenset(
    {
        "send_order",
        "modify_position",
        "close_position",
        "execute_market_order",
        "place_pending_order",
        "modify_order",
        "cancel_pending_order",
        "cancel_all_pending_orders",
        "cancel_pending_orders",
        "write_market_order",
        "write_pending_order",
    }
)

#: The ONLY callable adapter surface the commissioning tools may touch.
READ_ONLY_WHITELIST: frozenset[str] = frozenset(
    {
        # lifecycle (attach/detach to the ALREADY RUNNING terminal session)
        "connect",
        "disconnect",
        "is_connected",
        "connection_state",
        "diagnostics_summary",
        "configure_broker_identity",
        "clear_resolved_symbol_cache",
        "resubscribe_symbol",
        # identity / terminal
        "get_terminal_state",
        "get_account_info",
        "get_account_snapshot",
        # catalogue + specs
        "get_symbol_catalog",
        "get_symbol_info",
        "get_symbol_snapshot",
        "resolve_symbol",
        # market data
        "get_last_tick",
        "get_tick",
        "get_broker_tick",
        "get_rate_history",
        "get_historical_bars",
        "get_tick_history",
    }
)


class ReadOnlyBrokerGuard:
    """Transparent READ-ONLY proxy around a production broker adapter.

    * Attribute reads pass through (data/provenance fields).
    * Calls to whitelisted read methods pass through and are counted.
    * ANY other callable access -- and every known mutation method above all
      -- raises MutationBlockedError and records a tripwire event. The
      commissioning summary FAILS if the tripwire is non-empty.
    """

    def __init__(self, inner: Any) -> None:
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_read_calls", {})
        object.__setattr__(self, "_tripwire", [])

    @property
    def tripwire(self) -> list[dict[str, Any]]:
        return list(object.__getattribute__(self, "_tripwire"))

    @property
    def read_calls(self) -> dict[str, int]:
        return dict(object.__getattribute__(self, "_read_calls"))

    def __getattr__(self, name: str) -> Any:
        # FAIL CLOSED FIRST: decide on the NAME before touching the inner
        # object, so a mutation attempt is blocked and recorded even when the
        # wrapped adapter does not expose that method at all.
        if name in MUTATING_METHODS:
            trip = object.__getattribute__(self, "_tripwire")
            trip.append(
                {
                    "at": datetime.now(UTC).isoformat(),
                    "method": name,
                    "known_mutation": True,
                }
            )
            raise MutationBlockedError(
                f"READ-ONLY COMMISSIONING GUARD: adapter method '{name}' is a "
                f"broker mutation and is NEVER permitted during first-stage "
                f"commissioning."
            )
        inner = object.__getattribute__(self, "_inner")
        try:
            attr = getattr(inner, name)
        except AttributeError:
            # unknown attribute on the inner adapter: fail closed as well
            trip = object.__getattribute__(self, "_tripwire")
            trip.append(
                {
                    "at": datetime.now(UTC).isoformat(),
                    "method": name,
                    "known_mutation": False,
                }
            )
            raise MutationBlockedError(
                f"READ-ONLY COMMISSIONING GUARD: unknown adapter member "
                f"'{name}' refused (fail closed)."
            ) from None
        if not callable(attr):
            return attr

        if name not in READ_ONLY_WHITELIST:
            trip = object.__getattribute__(self, "_tripwire")
            trip.append(
                {
                    "at": datetime.now(UTC).isoformat(),
                    "method": name,
                    "known_mutation": False,
                }
            )
            raise MutationBlockedError(
                f"READ-ONLY COMMISSIONING GUARD: adapter method '{name}' is not "
                f"on the read-only whitelist permitted during first-stage "
                f"commissioning. No broker mutation is possible through this "
                f"guard."
            )

        def counted(*args: Any, **kwargs: Any) -> Any:
            calls = object.__getattribute__(self, "_read_calls")
            calls[name] = calls.get(name, 0) + 1
            return attr(*args, **kwargs)

        return counted


# --------------------------------------------------------------------------
# Environment + config safety
# --------------------------------------------------------------------------


def assert_environment_safe() -> dict[str, Any]:
    """Refuse to run when any LIVE-enabling environment variable is present."""
    problems: list[str] = []
    if os.environ.get("NEXUS_ALLOW_LIVE", "").strip():
        problems.append(
            "NEXUS_ALLOW_LIVE is set in the environment -- commissioning "
            "REFUSES to run. Remove it and retry."
        )
    info = {
        "nexus_allow_live_set": bool(os.environ.get("NEXUS_ALLOW_LIVE", "").strip()),
        "nexus_audit_db": os.environ.get("NEXUS_AUDIT_DB", ""),
        "nexus_mandate_yaml": os.environ.get("NEXUS_MANDATE_YAML", ""),
    }
    if problems:
        raise RuntimeError("; ".join(problems))
    return info


def repo_root() -> Path:
    """The repository root (…/NexusTradingForexBot) from this file's location."""
    return Path(__file__).resolve().parents[3]


def ensure_import_path() -> Path:
    """Make the production package importable from a source checkout."""
    import sys

    root = repo_root()
    src = str(root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    return root


def build_safe_config() -> Any:
    """Real production AppConfig with commissioning safety FORCED in memory.

    NEVER written to any file. Forced values:
      * execution.mode            -> SHADOW (live data + analysis, no execution)
      * execution.live_arming_enabled -> False
      * execution.authorization_mandate_digest -> "" (nothing installed)
      * execution.live.auto_arm   -> False
      * execution.enabled_symbols -> []  (FULL broker universe; the old fixed
        pair list must never gate commissioning -- owner order PHASE 3)
      * execution.require_local_authorization -> False (unchanged default;
        SHADOW never mutates regardless)
    """
    ensure_import_path()
    from nexus_scalp.configuration.config import AppConfig
    from nexus_scalp.domain.enums import ExecutionMode

    cfg = AppConfig.load_from_yaml(repo_root() / "configs" / "base.yaml")
    cfg.execution.mode = ExecutionMode.SHADOW
    cfg.execution.live_arming_enabled = False
    cfg.execution.authorization_mandate_digest = ""
    cfg.execution.require_local_authorization = False
    cfg.execution.live.auto_arm = False
    cfg.execution.enabled_symbols = []  # FULL dynamic broker universe
    return cfg


# --------------------------------------------------------------------------
# Evidence writer (JSON + CSV, self-contained directory)
# --------------------------------------------------------------------------


@dataclass
class StageResult:
    stage: str
    title: str
    provenance: str
    status: str = "NOT_RUN"  # PASS | FAIL | SKIPPED | BLOCKED
    started_utc: str = ""
    finished_utc: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    csv_exports: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


class EvidenceWriter:
    """Self-contained evidence directory with JSON + CSV exports + manifest."""

    def __init__(self, evidence_dir: Path) -> None:
        self.root = Path(evidence_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "csv").mkdir(exist_ok=True)
        (self.root / "logs").mkdir(exist_ok=True)
        self._stages: list[dict[str, Any]] = []

    def write_stage(self, result: StageResult) -> Path:
        d = result.to_dict()
        self._stages.append(d)
        path = self.root / f"{result.stage}.json"
        path.write_text(json.dumps(d, indent=2, default=str), encoding="utf-8")
        return path

    def write_csv(self, name: str, rows: list[dict[str, Any]]) -> Path | None:
        if not rows:
            return None
        path = self.root / "csv" / f"{name}.csv"
        keys: list[str] = []
        for row in rows:
            for k in row.keys():
                if k not in keys:
                    keys.append(k)
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=keys)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: _flat(v) for k, v in row.items()})
        return path

    def append_log(self, name: str, line: str) -> None:
        with (self.root / "logs" / name).open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(UTC).isoformat()} {line}\n")

    def write_manifest(self, extra: dict[str, Any] | None = None) -> Path:
        files = {}
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and p.name != "manifest.json":
                files[str(p.relative_to(self.root))] = {
                    "bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                }
        manifest = {
            "generated_utc": datetime.now(UTC).isoformat(),
            "provenance_statement": (
                "Every stage JSON carries an explicit provenance field. "
                "AUTHENTIC_MT5 = read from the real logged-in MT5 terminal on "
                "the owner's Windows computer. FIXTURE/MOCK/HISTORICAL_EXPORT "
                "results are OFFLINE and are never broker evidence."
            ),
            "stages": self._stages,
            "files": files,
            **(extra or {}),
        }
        path = self.root / "manifest.json"
        path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
        return path


def _flat(v: Any) -> Any:
    if isinstance(v, dict | list | tuple):
        return json.dumps(v, default=str)
    return v


# --------------------------------------------------------------------------
# Deterministic offline fixture adapter (SELFTEST / LINUX TESTS ONLY)
# --------------------------------------------------------------------------


class FixtureBrokerAdapter:
    """FIXTURE-labelled deterministic adapter for offline selftests.

    It implements the same read-method surface the stages use, returns
    clearly-labelled deterministic data, and exists ONLY so the package can
    be unit-tested on Linux and smoke-run without a terminal. Every stage
    run against it is stamped provenance=FIXTURE and the report prints
    OFFLINE -- NEVER authentic broker evidence.
    """

    provenance = Provenance.FIXTURE

    #: FIXTURE universe spanning every mandated asset class (labelled).
    CATALOG = [
        {"name": "EURUSD", "description": "Euro vs US Dollar (FIXTURE)", "path": "Forex\\Majors", "visible": True, "trade_mode": 4, "digits": 5, "point": 0.00001, "spread": 12, "trade_contract_size": 100000.0, "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "GBPUSD", "description": "Great Britain Pound vs US Dollar (FIXTURE)", "path": "Forex\\Majors", "visible": True, "trade_mode": 4, "digits": 5, "point": 0.00001, "spread": 15, "trade_contract_size": 100000.0, "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "USDJPY", "description": "US Dollar vs Japanese Yen (FIXTURE)", "path": "Forex\\Majors", "visible": True, "trade_mode": 4, "digits": 3, "point": 0.001, "spread": 14, "trade_contract_size": 100000.0, "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "JPY"},
        {"name": "XAUUSD", "description": "Gold vs US Dollar (FIXTURE)", "path": "Metals", "visible": True, "trade_mode": 4, "digits": 2, "point": 0.01, "spread": 25, "trade_contract_size": 100.0, "volume_min": 0.01, "volume_max": 50.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "XAGUSD", "description": "Silver vs US Dollar (FIXTURE)", "path": "Metals", "visible": True, "trade_mode": 4, "digits": 3, "point": 0.001, "spread": 30, "trade_contract_size": 5000.0, "volume_min": 0.01, "volume_max": 50.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "US30", "description": "Dow Jones 30 Index (FIXTURE)", "path": "Indices", "visible": True, "trade_mode": 4, "digits": 1, "point": 0.1, "spread": 20, "trade_contract_size": 1.0, "volume_min": 0.1, "volume_max": 100.0, "volume_step": 0.1, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "WTIUSD", "description": "WTI Crude Oil (FIXTURE)", "path": "Energy", "visible": True, "trade_mode": 4, "digits": 2, "point": 0.01, "spread": 5, "trade_contract_size": 1000.0, "volume_min": 0.01, "volume_max": 50.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "BTCUSD", "description": "Bitcoin vs US Dollar (FIXTURE)", "path": "Crypto", "visible": True, "trade_mode": 4, "digits": 2, "point": 0.01, "spread": 100, "trade_contract_size": 1.0, "volume_min": 0.01, "volume_max": 10.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
        {"name": "CORN", "description": "Corn Futures (FIXTURE)", "path": "Commodities", "visible": True, "trade_mode": 4, "digits": 2, "point": 0.01, "spread": 4, "trade_contract_size": 100.0, "volume_min": 0.01, "volume_max": 50.0, "volume_step": 0.01, "trade_stops_level": 0, "trade_freeze_level": 0, "currency_profit": "USD"},
    ]

    def __init__(self) -> None:
        self._connected = False
        self._identity = {"magic": None, "bot_symbol": None}

    # lifecycle ------------------------------------------------------------
    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def connection_state(self) -> dict[str, Any]:
        return {"state": "FIXTURE_CONNECTED" if self._connected else "DISCONNECTED"}

    def diagnostics_summary(self) -> dict[str, Any]:
        return {"fixture": True, "calls": "deterministic"}

    def configure_broker_identity(self, *, magic: Any = None, bot_symbol: Any = None) -> None:
        self._identity = {"magic": magic, "bot_symbol": bot_symbol}

    def clear_resolved_symbol_cache(self) -> None:
        return None

    def resubscribe_symbol(self, symbol: str) -> None:
        return None

    # identity ---------------------------------------------------------------
    def get_terminal_state(self) -> dict[str, Any]:
        return {
            "available": self._connected,
            "name": "MetaTrader 5 (FIXTURE)",
            "company": "FIXTURE_BROKER",
            "connected": self._connected,
            "trade_allowed": False,
            "trade_expert": False,
            "path": "C:\\Program Files\\MetaTrader 5\\terminal64.exe",
            "connection": self.connection_state(),
        }

    def get_account_snapshot(self) -> Any:
        ensure_import_path()
        from nexus_scalp.adapters.mt5.providers import AccountSnapshot

        return AccountSnapshot(
            available=True,
            source="FIXTURE",
            login=10001234,
            server="FixtureBroker-Demo",
            company="FIXTURE_BROKER",
            currency="USD",
            trade_mode=0,
            leverage=100,
            balance=10000.0,
            equity=10000.0,
            margin=0.0,
            margin_free=10000.0,
        )

    def get_account_info(self) -> Any:
        ensure_import_path()
        from nexus_scalp.domain.models import AccountInfo

        return AccountInfo(
            login=10001234,
            trade_mode=0,
            leverage=100,
            balance=10000.0,
            equity=10000.0,
            margin=0.0,
            margin_free=10000.0,
            currency="USD",
        )

    # catalogue + specs --------------------------------------------------------
    def get_symbol_catalog(self) -> list[Any]:
        return [dict(row) for row in self.CATALOG]

    def _row(self, symbol: str) -> dict[str, Any] | None:
        for row in self.CATALOG:
            if row["name"].upper() == str(symbol).upper():
                return dict(row)
        return None

    def resolve_symbol(self, symbol: str) -> str | None:
        row = self._row(symbol)
        return row["name"] if row else None

    def get_symbol_snapshot(self, symbol: str) -> Any:
        ensure_import_path()
        from nexus_scalp.adapters.mt5.providers import SymbolSnapshot

        row = self._row(symbol)
        if row is None:
            return SymbolSnapshot().as_error("symbol_info", None, "FIXTURE symbol not found")
        tick = self.get_broker_tick(symbol)
        return SymbolSnapshot(
            available=True,
            source="FIXTURE",
            spec={
                "name": row["name"],
                "digits": row["digits"],
                "point": row["point"],
                "trade_tick_size": row["point"],
                "trade_tick_value": 1.0,
                "volume_min": row["volume_min"],
                "volume_max": row["volume_max"],
                "volume_step": row["volume_step"],
                "trade_stops_level": row["trade_stops_level"],
                "trade_freeze_level": row["trade_freeze_level"],
                "trade_contract_size": row["trade_contract_size"],
                "currency_profit": row["currency_profit"],
            },
            tick={"bid": tick.bid, "ask": tick.ask, "time": tick.time},
        )

    def get_symbol_info(self, symbol: str) -> Any:
        ensure_import_path()
        from nexus_scalp.domain.models import SymbolInfo

        row = self._row(symbol)
        if row is None:
            raise RuntimeError(f"FIXTURE symbol not found: {symbol}")
        return SymbolInfo(
            symbol=row["name"],
            digits=row["digits"],
            point=row["point"],
            tick_size=row["point"],
            tick_value=1.0,
            volume_min=row["volume_min"],
            volume_max=row["volume_max"],
            volume_step=row["volume_step"],
            stops_level=row["trade_stops_level"],
            freeze_level=row["trade_freeze_level"],
            trade_contract_size=row["trade_contract_size"],
            currency_profit=row["currency_profit"],
        )

    # market data ---------------------------------------------------------------
    _BASES = {"EURUSD": 1.085, "GBPUSD": 1.27, "USDJPY": 157.0, "XAUUSD": 2650.0,
              "XAGUSD": 31.0, "US30": 44000.0, "WTIUSD": 70.0, "BTCUSD": 95000.0,
              "CORN": 440.0}

    def _price(self, symbol: str) -> float:
        return self._BASES.get(str(symbol).upper(), 100.0)

    def get_broker_tick(self, symbol: str) -> Any:
        ensure_import_path()
        from nexus_scalp.adapters.mt5.providers import BrokerTickSnapshot

        row = self._row(symbol)
        if row is None:
            return BrokerTickSnapshot(symbol=symbol, available=False)
        base = self._price(symbol)
        spread = row["spread"] * row["point"]
        now = datetime.now(UTC)
        return BrokerTickSnapshot(
            symbol=row["name"],
            available=True,
            source="FIXTURE",
            bid=round(base, row["digits"]),
            ask=round(base + spread, row["digits"]),
            last=round(base, row["digits"]),
            volume=1.0,
            flags=6,
            time_msc=int(now.timestamp() * 1000),
            time=int(now.timestamp()),
            time_utc=now,
            freshness_ms=0.0,
        )

    def get_last_tick(self, symbol: str) -> Any:
        ensure_import_path()
        from nexus_scalp.domain.models import TickData

        snap = self.get_broker_tick(symbol)
        if not snap.available:
            raise RuntimeError(f"FIXTURE no tick for {symbol}")
        return TickData(
            symbol=symbol, timestamp=snap.time_utc, bid=snap.bid, ask=snap.ask,
            last=snap.last or 0.0, volume=float(snap.volume or 0.0), flags=snap.flags or 0,
        )

    get_tick = get_last_tick

    def get_rate_history(self, symbol: str, timeframe: str = "M1", count: int = 100, from_utc: Any = None) -> list[Any]:
        ensure_import_path()
        from nexus_scalp.adapters.mt5.providers import RateBarSnapshot

        row = self._row(symbol)
        if row is None:
            return []
        minutes = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}.get(timeframe, 1)
        base = self._price(symbol)
        now = datetime.now(UTC).replace(second=0, microsecond=0)
        out = []
        for i in range(count, 0, -1):
            ts = now.timestamp() - i * minutes * 60
            wobble = ((i * 7919) % 13 - 6) * row["point"] * 10
            o = base + wobble
            c = base + wobble + ((i * 104729) % 7 - 3) * row["point"] * 5
            h = max(o, c) + 5 * row["point"]
            lo = min(o, c) - 5 * row["point"]
            out.append(
                RateBarSnapshot(
                    available=True,
                    source="FIXTURE",
                    time=int(ts),
                    time_utc=datetime.fromtimestamp(ts, tz=UTC),
                    open=round(o, row["digits"]), high=round(h, row["digits"]),
                    low=round(lo, row["digits"]), close=round(c, row["digits"]),
                    tick_volume=100 + i % 50, spread=row["spread"], real_volume=0,
                )
            )
        return out

    def get_historical_bars(self, symbol: str, timeframe: str = "M1", count: int = 100) -> list[Any]:
        ensure_import_path()
        from nexus_scalp.market_data.bar_aggregator import BarData

        bars = []
        for snap in self.get_rate_history(symbol, timeframe, count):
            bars.append(
                BarData(
                    symbol=str(symbol).upper(),
                    timeframe=timeframe,
                    timestamp=snap.time_utc, open=snap.open, high=snap.high,
                    low=snap.low, close=snap.close, tick_volume=int(snap.tick_volume),
                    is_complete=True,
                )
            )
        return bars
