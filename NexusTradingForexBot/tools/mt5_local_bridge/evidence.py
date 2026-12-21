"""Read-only evidence collector for an already-open local MT5 terminal.

The collector deliberately exposes no login, order_send, order_modify, cancel,
or close methods. All calls are metadata/market/history reads through the
official MetaTrader5 Python API. Account identifiers are reduced to a one-way
fingerprint before persistence or API publication.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import time
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from nexus_scalp.adapters.mt5.providers import broker_epoch_to_utc

REQUIRED_PAIRS = (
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
TIMEFRAMES = ("M1", "M5", "M15", "H1")
TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
SCHEMA = "nexus.mt5.readonly.v1"


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    names = getattr(getattr(obj, "dtype", None), "names", None)
    if names and name in names:
        try:
            return obj[name]
        except (IndexError, KeyError, TypeError, ValueError):
            return default
    return getattr(obj, name, default)


def _primitive(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    dtype_names = getattr(getattr(value, "dtype", None), "names", None)
    if dtype_names:
        return {str(name): _primitive(value[name]) for name in dtype_names}
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat()
    if hasattr(value, "_asdict"):
        return {str(k): _primitive(v) for k, v in value._asdict().items()}
    if isinstance(value, dict):
        return {str(k): _primitive(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_primitive(v) for v in value]
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            return str(value)


def _canonical_json(value: Any) -> str:
    return json.dumps(_primitive(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("UTC-aware datetime required")
    return value.astimezone(UTC)


def account_fingerprint(account: Any, terminal: Any) -> str:
    """Match the canonical local-authorization fingerprint; never return raw identity."""
    login = _field(account, "login")
    server = _field(account, "server")
    mode = _field(account, "trade_mode")
    currency = _field(account, "currency")
    terminal_path = _field(terminal, "path")
    company = _field(account, "company") or _field(terminal, "company")
    if not isinstance(login, int) or login <= 0:
        raise ValueError("account login identity unavailable")
    required = (server, mode, currency, terminal_path, company)
    if any(value is None or not str(value).strip() for value in required):
        raise ValueError("complete account and terminal identity required")
    canonical = {
        "login": login,
        "server": str(server).strip().casefold(),
        "trade_mode": int(mode),
        "currency": str(currency).strip().upper(),
        "terminal_path": str(terminal_path).strip().replace("/", "\\").casefold(),
        "company": str(company).strip().casefold(),
    }
    identity = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def resolve_pair_symbols(raw_symbols: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """Map requested Forex pairs to broker aliases without guessing ambiguities."""
    symbols = list(raw_symbols or ())
    result: dict[str, dict[str, Any]] = {}
    for pair in REQUIRED_PAIRS:
        base, quote = pair[:3], pair[3:]
        candidates = [
            s
            for s in symbols
            if str(_field(s, "currency_base", "") or "").upper() == base
            and str(_field(s, "currency_profit", "") or "").upper() == quote
            and str(_field(s, "name", "") or "").strip()
        ]
        exact = [s for s in candidates if str(_field(s, "name", "")).upper() == pair]
        if len(exact) == 1:
            selected = exact[0]
            status = "RESOLVED_EXACT"
        elif len(candidates) == 1:
            selected = candidates[0]
            status = "RESOLVED_ALIAS"
        elif not candidates:
            selected = None
            status = "UNAVAILABLE"
        else:
            selected = None
            status = "AMBIGUOUS"
        result[pair] = {
            "requested_pair": pair,
            "status": status,
            "broker_symbol": str(_field(selected, "name", "")) if selected is not None else None,
            "candidates": sorted(str(_field(s, "name", "")) for s in candidates),
        }
    return result


class ReadOnlyEvidenceStore:
    """SQLite WAL evidence store; records are idempotent and account-fingerprinted."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS evidence_records (
                    account_fingerprint TEXT NOT NULL,
                    record_kind TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    market_time_utc TEXT,
                    retrieved_at_utc TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY(account_fingerprint, record_kind, record_key)
                );
                CREATE INDEX IF NOT EXISTS evidence_time_idx
                    ON evidence_records(record_kind, market_time_utc);
                CREATE TABLE IF NOT EXISTS current_inventory (
                    account_fingerprint TEXT NOT NULL,
                    inventory_kind TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    captured_at_utc TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY(account_fingerprint, inventory_kind, record_key)
                );
                CREATE TABLE IF NOT EXISTS retrieval_windows (
                    account_fingerprint TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    data_kind TEXT NOT NULL,
                    requested_from_utc TEXT NOT NULL,
                    requested_to_utc TEXT NOT NULL,
                    returned_count INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    retrieved_at_utc TEXT NOT NULL,
                    PRIMARY KEY(account_fingerprint, symbol, data_kind,
                                requested_from_utc, requested_to_utc)
                );
            """)

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=15)
        db.execute("PRAGMA busy_timeout=15000")
        return db

    @contextmanager
    def _connection(self):
        db = self.connect()
        try:
            yield db
            if db.in_transaction:
                db.commit()
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()

    def upsert(
        self,
        fingerprint: str,
        kind: str,
        key: str,
        payload: Any,
        market_time: datetime | None = None,
    ) -> None:
        retrieved = datetime.now(UTC).isoformat()
        market = _utc(market_time).isoformat() if market_time else None
        with self._connection() as db:
            db.execute(
                """INSERT INTO evidence_records
                (account_fingerprint,record_kind,record_key,market_time_utc,retrieved_at_utc,payload_json)
                VALUES (?,?,?,?,?,?) ON CONFLICT(account_fingerprint,record_kind,record_key)
                DO UPDATE SET market_time_utc=excluded.market_time_utc,
                              retrieved_at_utc=excluded.retrieved_at_utc,
                              payload_json=excluded.payload_json""",
                (fingerprint, kind, key, market, retrieved, _canonical_json(payload)),
            )

    def insert_if_absent(
        self,
        fingerprint: str,
        kind: str,
        key: str,
        payload: Any,
        market_time: datetime | None = None,
    ) -> bool:
        retrieved = datetime.now(UTC).isoformat()
        market = _utc(market_time).isoformat() if market_time else None
        with self._connection() as db:
            cursor = db.execute(
                """INSERT OR IGNORE INTO evidence_records
                (account_fingerprint,record_kind,record_key,market_time_utc,retrieved_at_utc,payload_json)
                VALUES (?,?,?,?,?,?)""",
                (fingerprint, kind, key, market, retrieved, _canonical_json(payload)),
            )
        return cursor.rowcount == 1

    def replace_current_inventory(
        self, fingerprint: str, kind: str, rows: Iterable[tuple[str, Any]], captured_at: datetime
    ) -> None:
        captured = _utc(captured_at).isoformat()
        serialized = [
            (fingerprint, kind, str(key), captured, _canonical_json(value)) for key, value in rows
        ]
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "DELETE FROM current_inventory WHERE account_fingerprint=? AND inventory_kind=?",
                (fingerprint, kind),
            )
            db.executemany("INSERT INTO current_inventory VALUES (?,?,?,?,?)", serialized)
            db.commit()

    def completed_window(
        self, fingerprint: str, symbol: str, kind: str, start: datetime, end: datetime
    ) -> tuple[int, str] | None:
        with self._connection() as db:
            row = db.execute(
                """SELECT returned_count,status FROM retrieval_windows
                WHERE account_fingerprint=? AND symbol=? AND data_kind=?
                AND requested_from_utc=? AND requested_to_utc=?""",
                (fingerprint, symbol, kind, _utc(start).isoformat(), _utc(end).isoformat()),
            ).fetchone()
        return (int(row[0]), str(row[1])) if row else None

    def record_window(
        self,
        fingerprint: str,
        symbol: str,
        kind: str,
        start: datetime,
        end: datetime,
        count: int,
        status: str,
    ) -> None:
        with self._connection() as db:
            db.execute(
                """INSERT OR REPLACE INTO retrieval_windows VALUES (?,?,?,?,?,?,?,?)""",
                (
                    fingerprint,
                    symbol,
                    kind,
                    _utc(start).isoformat(),
                    _utc(end).isoformat(),
                    int(count),
                    status,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def coverage(self, fingerprint: str, kind: str, symbol: str | None = None) -> dict[str, Any]:
        with self._connection() as db:
            if symbol:
                rows = db.execute(
                    """SELECT min(market_time_utc),max(market_time_utc),count(*)
                    FROM evidence_records WHERE account_fingerprint=? AND record_kind=?
                    AND json_extract(payload_json,'$.symbol')=?""",
                    (fingerprint, kind, symbol),
                ).fetchone()
            else:
                rows = db.execute(
                    """SELECT min(market_time_utc),max(market_time_utc),count(*)
                    FROM evidence_records WHERE account_fingerprint=? AND record_kind=?""",
                    (fingerprint, kind),
                ).fetchone()
        return {"from_utc": rows[0], "to_utc": rows[1], "records": rows[2]}


class ReadOnlyEvidenceCollector:
    """Collect account, symbol, position, order and actual market/history evidence."""

    def __init__(self, mt5: Any, store: ReadOnlyEvidenceStore) -> None:
        self.mt5 = mt5
        self.store = store
        self.last_snapshot: dict[str, Any] = {}
        self._sessions_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    def collect_snapshot(self, *, history_lookback_days: int | None = 30) -> dict[str, Any]:
        mt5 = self.mt5
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        captured = datetime.now(UTC)
        if terminal is None or account is None or not bool(_field(terminal, "connected", False)):
            raise RuntimeError("MT5 terminal/account snapshot unavailable or disconnected")

        fingerprint = account_fingerprint(account, terminal)
        for field_name in ("balance", "equity", "margin_free", "margin"):
            raw_value = _field(account, field_name)
            if raw_value is None:
                raise RuntimeError(f"required account field unavailable: {field_name}")
            try:
                number = float(raw_value)
            except (TypeError, ValueError):
                raise RuntimeError(f"invalid account field: {field_name}") from None
            if not math.isfinite(number) or (field_name != "margin_free" and number < 0):
                raise RuntimeError(f"non-finite or invalid account field: {field_name}")
        leverage = _field(account, "leverage")
        if (
            not isinstance(leverage, (int, float))
            or not math.isfinite(float(leverage))
            or leverage <= 0
        ):
            raise RuntimeError("account leverage is unavailable or invalid")
        if not str(_field(account, "currency", "") or "").strip():
            raise RuntimeError("account currency is unavailable")
        mode_num = int(_field(account, "trade_mode", -1))
        mode_names = {
            int(getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)): "DEMO",
            int(getattr(mt5, "ACCOUNT_TRADE_MODE_CONTEST", 1)): "CONTEST",
            int(getattr(mt5, "ACCOUNT_TRADE_MODE_REAL", 2)): "REAL",
        }
        broker = str(_field(terminal, "company", "") or _field(account, "company", "") or "")
        server = str(_field(account, "server", "") or "")
        login_text = str(_field(account, "login", "") or "")
        masked_login = f"***{login_text[-3:]}" if login_text else None
        account_row = {
            "schema": SCHEMA,
            "captured_at_utc": captured.isoformat(),
            "state": "CONNECTED_UNAPPROVED",
            "account_approval": "PENDING_LOCAL_APPROVAL",
            "account_fingerprint": fingerprint,
            "masked_login": masked_login,
            "broker": broker,
            "server": server,
            "account_type": mode_names.get(mode_num, f"UNKNOWN_{mode_num}"),
            "account_currency": str(_field(account, "currency", "") or ""),
            "balance": _field(account, "balance"),
            "equity": _field(account, "equity"),
            "free_margin": _field(account, "margin_free"),
            "used_margin": _field(account, "margin"),
            "margin_level": _field(account, "margin_level"),
            "leverage": _field(account, "leverage"),
            "account_trade_allowed": bool(_field(account, "trade_allowed", False)),
            "account_trade_expert": bool(_field(account, "trade_expert", False)),
            "terminal_connected": bool(_field(terminal, "connected", False)),
            "terminal_trade_allowed": bool(_field(terminal, "trade_allowed", False)),
            "terminal_path": str(_field(terminal, "path", "") or ""),
            "terminal_data_path": str(_field(terminal, "data_path", "") or ""),
            "trading_enabled": False,
        }
        self.store.upsert(fingerprint, "account", "current", account_row)

        raw_symbols = mt5.symbols_get()
        if raw_symbols is None:
            raise RuntimeError("MT5 symbols_get failed; cannot treat as empty universe")
        resolved = resolve_pair_symbols(raw_symbols)
        symbol_rows: dict[str, dict[str, Any]] = {}
        symbol_info_fn = getattr(mt5, "symbol_info", None)
        tick_fn = getattr(mt5, "symbol_info_tick", None)
        sessions_fn = getattr(mt5, "symbol_info_session_trade", None)
        for requested, resolution in resolved.items():
            row = {
                **resolution,
                "spec": None,
                "tick": None,
                "sessions": [],
                "session_status": "UNKNOWN",
            }
            actual = resolution["broker_symbol"]
            if actual and callable(symbol_info_fn):
                spec = symbol_info_fn(actual)
                if spec is not None:
                    actual_base = str(_field(spec, "currency_base", "") or "").upper()
                    actual_quote = str(_field(spec, "currency_profit", "") or "").upper()
                    if actual_base != requested[:3] or actual_quote != requested[3:]:
                        row["status"] = "SPEC_MISMATCH"
                        row["mapping_validation"] = (
                            "BLOCKED_CURRENCY_LEGS_DIFFER_FROM_APPROVED_PAIR"
                        )
                    elif str(_field(spec, "name", "") or "") != actual:
                        row["status"] = "SPEC_MISMATCH"
                        row["mapping_validation"] = "BLOCKED_BROKER_SPEC_NAME_MISMATCH"
                    else:
                        row["mapping_validation"] = "VERIFIED_PAIR_LEGS_AND_NAME"
                    row["spec"] = {
                        name: _primitive(_field(spec, name))
                        for name in (
                            "name",
                            "currency_base",
                            "currency_profit",
                            "currency_margin",
                            "digits",
                            "point",
                            "trade_tick_size",
                            "trade_tick_value",
                            "trade_contract_size",
                            "volume_min",
                            "volume_max",
                            "volume_step",
                            "trade_mode",
                            "trade_exemode",
                            "filling_mode",
                            "trade_stops_level",
                            "trade_freeze_level",
                            "visible",
                            "path",
                            "description",
                        )
                    }
                if callable(tick_fn):
                    tick = tick_fn(actual)
                    if tick is not None:
                        row["tick"] = {
                            name: _primitive(_field(tick, name))
                            for name in (
                                "time",
                                "time_msc",
                                "bid",
                                "ask",
                                "last",
                                "volume",
                                "volume_real",
                                "flags",
                            )
                        }
                        tms = _field(tick, "time_msc")
                        sec = (float(tms) / 1000.0) if tms else float(_field(tick, "time", 0) or 0)
                        market_utc = broker_epoch_to_utc(sec) if sec > 0 else None
                        row["tick"]["market_time_utc"] = (
                            market_utc.isoformat() if market_utc else None
                        )
                        bid = _field(tick, "bid")
                        ask = _field(tick, "ask")
                        row["tick"]["spread"] = (
                            float(ask) - float(bid) if ask is not None and bid is not None else None
                        )
                        point = row.get("spec", {}).get("point") if row.get("spec") else None
                        row["tick"]["spread_points"] = (
                            (float(ask) - float(bid)) / float(point)
                            if ask is not None and bid is not None and point not in (None, 0)
                            else None
                        )
                        market_text = row["tick"].get("market_time_utc")
                        if market_text:
                            market_dt = datetime.fromisoformat(market_text)
                            age_seconds = (captured - market_dt).total_seconds()
                            row["tick"]["freshness_ms"] = max(0.0, age_seconds * 1000.0)
                            row["tick"]["stale"] = age_seconds < -2.0 or age_seconds > 30.0
                            row["tick"]["freshness_status"] = (
                                "STALE" if row["tick"]["stale"] else "FRESH"
                            )
                        else:
                            row["tick"]["freshness_ms"] = None
                            row["tick"]["stale"] = True
                            row["tick"]["freshness_status"] = "UNKNOWN"
                if callable(sessions_fn):
                    cached = self._sessions_cache.get(actual)
                    if cached and time.monotonic() - cached[0] < 300:
                        row["sessions"] = list(cached[1])
                    else:
                        for day in range(7):
                            for index in range(10):
                                try:
                                    session = sessions_fn(actual, day, index)
                                except Exception:
                                    session = None
                                if session is None:
                                    break
                                row["sessions"].append(
                                    {
                                        "day_of_week": day,
                                        "session_index": index,
                                        "from": _primitive(_field(session, "from")),
                                        "to": _primitive(_field(session, "to")),
                                        "timezone": "BROKER_SERVER_UNSPECIFIED",
                                    }
                                )
                        self._sessions_cache[actual] = (time.monotonic(), list(row["sessions"]))
                    if row["sessions"]:
                        row["session_status"] = "REPORTED_BROKER_LOCAL"
            symbol_rows[requested] = row
            self.store.upsert(fingerprint, "symbol", requested, {"symbol": requested, **row})

        positions = self._read_collection("positions_get", fingerprint, "position", "ticket")
        pending = self._read_collection("orders_get", fingerprint, "pending_order", "ticket")
        history_orders: list[dict[str, Any]] = []
        deals: list[dict[str, Any]] = []
        if history_lookback_days is not None:
            start = captured - timedelta(days=max(1, int(history_lookback_days)))
            history_orders = self._read_history(
                "history_orders_get", fingerprint, "history_order", start, captured
            )
            deals = self._read_history("history_deals_get", fingerprint, "deal", start, captured)
        result = {
            "schema": SCHEMA,
            "captured_at_utc": captured.isoformat(),
            "account": account_row,
            "symbols": symbol_rows,
            "positions": positions,
            "pending_orders": pending,
            "historical_orders": history_orders,
            "deals": deals,
            "trading_enabled": False,
        }
        self.last_snapshot = result
        return result

    def _read_collection(
        self, method: str, fingerprint: str, kind: str, key_name: str
    ) -> list[dict[str, Any]]:
        fn = getattr(self.mt5, method, None)
        if not callable(fn):
            raise RuntimeError(f"MT5 {method} is unsupported")
        rows = fn()
        if rows is None:
            raise RuntimeError(f"MT5 {method} failed; null is not an empty result")
        result = []
        for raw in rows:
            payload = _primitive(raw)
            if not isinstance(payload, dict):
                continue
            key = str(payload.get(key_name, "") or "")
            if not key:
                raise RuntimeError(f"MT5 {method} row has no {key_name}")
            self.store.upsert(fingerprint, kind, key, payload)
            result.append(payload)
        self.store.replace_current_inventory(
            fingerprint, kind, ((str(row[key_name]), row) for row in result), datetime.now(UTC)
        )
        return result

    def _read_history(
        self, method: str, fingerprint: str, kind: str, start: datetime, end: datetime
    ) -> list[dict[str, Any]]:
        fn = getattr(self.mt5, method, None)
        if not callable(fn):
            return []
        raw = fn(_utc(start), _utc(end))
        if raw is None:
            raise RuntimeError(f"MT5 {method} failed; null is not empty history")
        result = []
        for row in raw:
            payload = _primitive(row)
            if not isinstance(payload, dict):
                continue
            stable = payload.get("ticket") or payload.get("deal") or payload.get("order")
            if stable is None:
                stable = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
            epoch = payload.get("time_msc") or payload.get("time")
            market_time = None
            if epoch is not None:
                seconds = float(epoch) / 1000 if float(epoch) > 10**11 else float(epoch)
                market_time = broker_epoch_to_utc(seconds)
            self.store.upsert(fingerprint, kind, str(stable), payload, market_time)
            result.append(payload)
        return result

    def download_history(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        *,
        timeframes: tuple[str, ...] = TIMEFRAMES,
        ticks: bool = True,
        chunk_days: int = 1,
    ) -> dict[str, Any]:
        """Fetch actual broker tick/candle data in bounded UTC chunks; no synthetic fallback."""
        start, end = _utc(start), _utc(end)
        if end <= start:
            raise ValueError("history end must be after start")
        step = timedelta(days=max(1, int(chunk_days)))
        summary: dict[str, Any] = {
            "symbol": symbol,
            "from_utc": start.isoformat(),
            "to_utc": end.isoformat(),
            "ticks": 0,
            "duplicate_ticks": 0,
            "skipped_completed_windows": 0,
            "duplicate_bars": 0,
            "bars": {},
            "gaps": [],
            "quality_issues": [],
        }
        cursor = start
        while cursor < end:
            stop = min(end, cursor + step)
            if ticks:
                self._download_ticks_chunk(symbol, cursor, stop, summary)
            for timeframe in timeframes:
                self._download_rates_chunk(symbol, timeframe, cursor, stop, summary)
            cursor = stop
        return summary

    def _download_ticks_chunk(
        self, symbol: str, start: datetime, end: datetime, summary: dict[str, Any]
    ) -> None:
        fingerprint = self.last_snapshot.get("account", {}).get("account_fingerprint")
        if not fingerprint:
            raise RuntimeError("collect account snapshot before storing history")
        previous = self.store.completed_window(fingerprint, symbol, "ticks", start, end)
        if previous:
            summary["skipped_completed_windows"] += 1
            if previous[0] == 0:
                summary["gaps"].append(
                    {
                        "kind": "ticks",
                        "from": start.isoformat(),
                        "to": end.isoformat(),
                        "status": "PREVIOUSLY_RECORDED_EMPTY_WINDOW",
                    }
                )
            return
        fn = getattr(self.mt5, "copy_ticks_range", None)
        if not callable(fn):
            summary["gaps"].append(
                {
                    "kind": "ticks",
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "status": "UNSUPPORTED_BY_PROVIDER",
                }
            )
            return
        flag = getattr(self.mt5, "COPY_TICKS_ALL", 0)
        rows = fn(symbol, start, end, flag)
        if rows is None:
            raise RuntimeError("copy_ticks_range failed; null is not empty tick history")
        status = "DATA" if len(rows) else "NO_RECORDS_RETURNED"
        if not rows:
            summary["gaps"].append(
                {
                    "kind": "ticks",
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "status": status,
                }
            )
        seen: set[str] = set()
        previous_epoch: float | None = None
        dataset = hashlib.sha256(
            f"{fingerprint}|{symbol}|ticks|{start.isoformat()}|{end.isoformat()}".encode()
        ).hexdigest()[:24]
        for raw in rows:
            payload = _primitive(raw)
            time_msc = _field(raw, "time_msc")
            epoch = float(time_msc) / 1000 if time_msc else float(_field(raw, "time", 0) or 0)
            market = broker_epoch_to_utc(epoch) if epoch > 0 else None
            if (
                market is None
                or market < start - timedelta(seconds=1)
                or market > end + timedelta(seconds=1)
            ):
                summary["quality_issues"].append(
                    {"kind": "tick", "status": "TIMESTAMP_OUTSIDE_REQUESTED_WINDOW"}
                )
            if previous_epoch is not None and epoch < previous_epoch:
                summary["quality_issues"].append(
                    {"kind": "tick", "status": "NON_MONOTONIC_TIMESTAMP"}
                )
            previous_epoch = epoch
            signature = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
            if signature in seen:
                summary["duplicate_ticks"] += 1
            else:
                payload = {
                    "symbol": symbol,
                    "source": "MT5_BROKER",
                    "dataset_id": dataset,
                    **payload,
                }
                if not self.store.insert_if_absent(fingerprint, "tick", signature, payload, market):
                    summary["duplicate_ticks"] += 1
            seen.add(signature)
        self.store.record_window(fingerprint, symbol, "ticks", start, end, len(rows), status)
        summary["ticks"] += len(rows)

    def _download_rates_chunk(
        self, symbol: str, timeframe: str, start: datetime, end: datetime, summary: dict[str, Any]
    ) -> None:
        fingerprint = self.last_snapshot.get("account", {}).get("account_fingerprint")
        if not fingerprint:
            raise RuntimeError("collect account snapshot before storing history")
        previous = self.store.completed_window(fingerprint, symbol, timeframe, start, end)
        if previous:
            summary["skipped_completed_windows"] += 1
            summary["bars"].setdefault(timeframe, 0)
            if previous[0] == 0:
                summary["gaps"].append(
                    {
                        "kind": timeframe,
                        "from": start.isoformat(),
                        "to": end.isoformat(),
                        "status": "PREVIOUSLY_RECORDED_EMPTY_WINDOW",
                    }
                )
            return
        fn = getattr(self.mt5, "copy_rates_range", None)
        tf = getattr(self.mt5, f"TIMEFRAME_{timeframe}", None)
        if not callable(fn) or tf is None:
            summary["gaps"].append(
                {
                    "kind": timeframe,
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "status": "UNSUPPORTED_BY_PROVIDER",
                }
            )
            return
        rows = fn(symbol, tf, start, end)
        if rows is None:
            raise RuntimeError(f"copy_rates_range({timeframe}) failed; null is not empty history")
        bucket = summary["bars"].setdefault(timeframe, 0)
        status = "DATA" if len(rows) else "NO_RECORDS_RETURNED"
        if not rows:
            summary["gaps"].append(
                {
                    "kind": timeframe,
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "status": status,
                }
            )
        expected = TIMEFRAME_MINUTES[timeframe] * 60
        previous_epoch: int | None = None
        seen_epochs: set[int] = set()
        for raw in rows:
            payload = _primitive(raw)
            epoch = int(_field(raw, "time", 0) or 0)
            o, h, low, close = (
                float(_field(raw, name, 0) or 0) for name in ("open", "high", "low", "close")
            )
            quality = "OK"
            if (
                not all(math.isfinite(x) and x > 0 for x in (o, h, low, close))
                or h < max(o, close, low)
                or low > min(o, close, h)
            ):
                quality = "INVALID_OHLC"
                summary["quality_issues"].append({"kind": timeframe, "status": quality})
            market_dt = broker_epoch_to_utc(epoch) if epoch > 0 else None
            if market_dt is None or market_dt < start or market_dt > end:
                quality = "TIMESTAMP_OUTSIDE_REQUESTED_WINDOW"
                summary["quality_issues"].append({"kind": timeframe, "status": quality})
            if epoch in seen_epochs:
                summary["duplicate_bars"] += 1
                summary["quality_issues"].append(
                    {"kind": timeframe, "status": "DUPLICATE_BAR_TIMESTAMP"}
                )
            if previous_epoch is not None and epoch < previous_epoch:
                summary["quality_issues"].append(
                    {"kind": timeframe, "status": "NON_MONOTONIC_TIMESTAMP"}
                )
            if previous_epoch is not None and epoch > previous_epoch + expected:
                summary["gaps"].append(
                    {
                        "kind": timeframe,
                        "from_epoch": previous_epoch,
                        "to_epoch": epoch,
                        "status": "BAR_GAP",
                    }
                )
            seen_epochs.add(epoch)
            previous_epoch = epoch
            dataset = hashlib.sha256(
                f"{fingerprint}|{symbol}|{timeframe}|{start.isoformat()}|{end.isoformat()}".encode()
            ).hexdigest()[:24]
            payload = {
                "symbol": symbol,
                "timeframe": timeframe,
                **payload,
                "quality": quality,
                "dataset_id": dataset,
                "source": "MT5_BROKER",
            }
            self.store.upsert(
                fingerprint,
                "bar",
                f"{symbol}|{timeframe}|{epoch}",
                payload,
                broker_epoch_to_utc(epoch) if epoch > 0 else None,
            )
            bucket += 1
        self.store.record_window(fingerprint, symbol, timeframe, start, end, len(rows), status)
        summary["bars"][timeframe] = bucket
