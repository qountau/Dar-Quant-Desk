"""Regression: model lifecycle + trust anchor must work on BOTH providers.

PG-TRUST-ANCHOR-001 / PG-RESEARCH-OBS-001 follow the same defect class:
``AuditRepository._db_path`` holds the DSN under a pooled provider, so any
code that hands it to ``sqlite3.connect()`` — or gates itself on
``_is_sqlite`` and then returns — is dead on PostgreSQL while looking
fine on SQLite.

Two surfaces hit that class:

* ``ModelLifecycleRegistry.ensure_schema`` early-returned when the provider
  was not SQLite, so the 8 lifecycle extension columns (``lifecycle_status``
  foremost) were never added to a pooled database and the registry could not
  express CHAMPION at all.
* ``_verify_champion_registry_binding`` bailed with
  ``reason=no_sqlite_audit`` on any non-SQLite provider, so the governed
  champion row was never consulted — the anchor was inert by construction.

Both now route through ``adapters.database.provider_store`` (the same seam the
operational stores use), so behaviour must be identical on SQLite and a pooled
provider.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

import pytest
from psycopg.conninfo import conninfo_to_dict

from nexus_scalp.adapters.database.audit_repository import AuditRepository
from nexus_scalp.experience.provenance import ModelRegistry
from nexus_scalp.model_lifecycle.models import ModelStatus
from nexus_scalp.model_lifecycle.registry import (
    _EXTENSION_COLUMNS,
    ModelLifecycleRegistry,
)

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


_POOLED_TEST_DSN = os.environ.get("NSE_POOLED_PROVIDER_TEST_URL", "").strip()
_POOLED_TEST_DATABASE = "nse_pooled_test"
_POOLED_TEST_ROLE = "nse_test"
_DISPOSABLE_CONFIRMATION = "NSE_POOLED_PROVIDER_TEST_DISPOSABLE"


def _require_disposable_confirmation(value: str) -> None:
    if value.strip() != "YES":
        raise ValueError(
            f"set {_DISPOSABLE_CONFIRMATION}=YES only after confirming this is a separate disposable PostgreSQL service"
        )


def _validated_pooled_test_params(dsn: str) -> dict[str, str]:
    try:
        params = conninfo_to_dict(dsn)
    except Exception:
        raise ValueError(
            "NSE_POOLED_PROVIDER_TEST_URL could not be parsed; DSN details are withheld"
        ) from None
    if params.get("dbname") != _POOLED_TEST_DATABASE:
        raise ValueError("pooled-provider DSN must target the dedicated nse_pooled_test database")
    if params.get("user") != _POOLED_TEST_ROLE:
        raise ValueError("pooled-provider DSN must use the dedicated nse_test role")
    if params.get("password"):
        raise ValueError("pooled-provider DSN must omit passwords; use a protected PGPASSFILE")
    return params


def _make_repo(tmp_path: Path, *, sqlite: bool) -> AuditRepository:
    if sqlite:
        return AuditRepository(db_url=f"sqlite:///{tmp_path / 'audit.db'}")
    if not _POOLED_TEST_DSN:
        pytest.skip(
            "NSE_POOLED_PROVIDER_TEST_URL is not configured; genuine pooled PostgreSQL required"
        )
    try:
        _require_disposable_confirmation(os.environ.get(_DISPOSABLE_CONFIRMATION, ""))
        _validated_pooled_test_params(_POOLED_TEST_DSN)
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)
    # This test must be run as an isolated pytest node in a fresh process; the
    # audit fabric domain is process-global and must not be reused from another
    # provider/DSN. The dedicated DSN is never logged or included in failures.
    return AuditRepository(db_url=_POOLED_TEST_DSN)


def _columns_postgres(repo: AuditRepository) -> set[str]:
    from nexus_scalp.adapters.database.provider_store import query_rows

    rows = query_rows(
        repo,
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = ? AND table_schema = current_schema()",
        ("experience_model_registry",),
        operation="test.provider_portability.columns",
    )
    return {str(row["column_name"]) for row in rows}


def _columns_sqlite(path: Path, table: str) -> set[str]:
    conn = sqlite3.connect(path, timeout=5.0)
    try:
        return {str(r[1]) for r in conn.execute(f"PRAGMA table_info({table})")}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# ensure_schema is additive and provider-portable
# ---------------------------------------------------------------------------


def test_pooled_backend_requires_explicit_disposable_confirmation() -> None:
    with pytest.raises(ValueError, match="separate disposable PostgreSQL service"):
        _require_disposable_confirmation("")
    _require_disposable_confirmation("YES")


def test_pooled_provider_dsn_requires_dedicated_database_and_role() -> None:
    good = "postgresql://nse_test@127.0.0.1:55432/nse_pooled_test"
    assert _validated_pooled_test_params(good)["dbname"] == _POOLED_TEST_DATABASE
    with pytest.raises(ValueError, match="dedicated nse_pooled_test"):
        _validated_pooled_test_params("postgresql://nse_test@127.0.0.1:55432/production")
    with pytest.raises(ValueError, match="dedicated nse_test role"):
        _validated_pooled_test_params("postgresql://postgres@127.0.0.1:55432/nse_pooled_test")
    with pytest.raises(ValueError, match="omit passwords"):
        _validated_pooled_test_params(
            "postgresql://nse_test:do-not-use@127.0.0.1:55432/nse_pooled_test"
        )


@pytest.mark.parametrize("sqlite", [True, False])
def test_ensure_schema_no_longer_short_circuits_under_pooled_provider(
    sqlite: bool, tmp_path: Path
) -> None:
    """Require observable SQLite behavior or genuine pooled PostgreSQL proof.

    The pooled parameter is skipped unless ``NSE_POOLED_PROVIDER_TEST_URL``
    names the dedicated disposable ``nse_pooled_test`` database. When enabled,
    it verifies all eight columns, idempotent repeated initialization, and
    atomic rollback through the actual pooled write backend. An unreachable
    DSN, swallowed migration error, or route-only mock cannot pass this case.
    """
    repo = _make_repo(tmp_path, sqlite=sqlite)
    reg = ModelLifecycleRegistry(audit_repo=repo, model_registry=ModelRegistry(audit_repo=repo))

    try:
        reg.ensure_schema()
        if sqlite:
            cols = _columns_sqlite(tmp_path / "audit.db", "experience_model_registry")
            assert {column for column, _ in _EXTENSION_COLUMNS} <= cols
            return

        # This path runs only with the dedicated real pooled PostgreSQL DSN.
        # A swallowed exception or a route-only mock is not accepted as proof.
        cols_before = _columns_postgres(repo)
        assert {column for column, _ in _EXTENSION_COLUMNS} <= cols_before
        reg.ensure_schema()
        cols_after = _columns_postgres(repo)
        assert cols_after == cols_before

        from nexus_scalp.adapters.database.provider_store import queue_write, queue_write_batch

        probe_table = "m1_provider_portability_probe"
        assert queue_write(
            repo,
            f"CREATE TABLE IF NOT EXISTS {probe_table} (probe_id TEXT PRIMARY KEY)",
            (),
            operation="test.provider_portability.create_probe",
        )
        assert queue_write(
            repo,
            f"DELETE FROM {probe_table}",
            (),
            operation="test.provider_portability.clear_probe",
        )
        # The duplicate key forces statement two to fail. A genuine pooled
        # execute_batch must roll back statement one in the same transaction.
        batch_result = queue_write_batch(
            repo,
            [
                (f"INSERT INTO {probe_table} (probe_id) VALUES (?)", ("rollback-check",)),
                (f"INSERT INTO {probe_table} (probe_id) VALUES (?)", ("rollback-check",)),
            ],
            operation="test.provider_portability.atomic_rollback",
        )
        assert batch_result is False, "duplicate-key batch unexpectedly committed"
        from nexus_scalp.adapters.database.provider_store import query_rows

        degraded_before = repo.provider_read_degraded_total
        leftovers = query_rows(
            repo,
            f"SELECT probe_id FROM {probe_table}",
            (),
            operation="test.provider_portability.verify_rollback",
        )
        assert repo.provider_read_degraded_total == degraded_before, (
            "rollback verification read degraded; empty default is not evidence"
        )
        assert leftovers == [], "failed pooled batch left the first insert committed"
        assert queue_write(
            repo,
            f"DROP TABLE {probe_table}",
            (),
            operation="test.provider_portability.drop_probe",
        )
    finally:
        repo.close()


def test_ensure_schema_sqlite_is_idempotent(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, sqlite=True)
    reg = ModelLifecycleRegistry(audit_repo=repo, model_registry=ModelRegistry(audit_repo=repo))
    reg.ensure_schema()
    cols_before = _columns_sqlite(tmp_path / "audit.db", "experience_model_registry")
    reg.ensure_schema()
    cols_after = _columns_sqlite(tmp_path / "audit.db", "experience_model_registry")
    assert cols_before == cols_after
    assert all(c in cols_after for c, _t in _EXTENSION_COLUMNS)


# ---------------------------------------------------------------------------
# trust anchor: inert because the provider is wrong, not because SQLite is
# ---------------------------------------------------------------------------


def _anchor_from(store: object, model_path: Path) -> None:
    """Call ``ModelBundleStore._verify_champion_registry_binding``.

    The binding reads ``self.om.audit`` (or ``self.audit``) for the registry,
    so a bare object exposing those attributes exercises the real code path.
    """
    from nexus_scalp.application.live.model_bundle_store import ModelBundleStore

    ModelBundleStore._verify_champion_registry_binding(store, model_path, None)


def test_trust_anchor_no_longer_keys_on_is_sqlite(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The old code logged ``reason=no_sqlite_audit`` for a non-SQLite audit.

    The anchor now reads the champion row through the provider seam, so a repo
    whose audit is NOT SQLite still reaches the registry query.
    """
    calls: list[tuple[str, tuple]] = []

    def fake_query_rows(repo, sql, args=(), *, operation=""):
        calls.append((str(sql), tuple(args)))
        return []

    monkeypatch.setattr("nexus_scalp.adapters.database.provider_store.query_rows", fake_query_rows)

    class _FakeAudit:
        _is_sqlite = False

        _db_path = "postgresql://user:pw@invalid.invalid:5432/nse"

    class _Store:
        om = None
        audit = _FakeAudit()

    model_path = tmp_path / "model.pt"
    model_path.write_bytes(b"payload")

    _anchor_from(_Store(), model_path)

    assert calls, "trust anchor never consulted the provider seam under a pooled provider"
    assert "lifecycle_status" in calls[0][0]
    assert calls[0][1] == (ModelStatus.CHAMPION.value,)


def test_trust_anchor_verifies_champion_on_sqlite(tmp_path: Path) -> None:
    """End-to-end on SQLite: a matching champion fingerprint is accepted."""
    repo = _make_repo(tmp_path, sqlite=True)
    reg = ModelLifecycleRegistry(audit_repo=repo, model_registry=ModelRegistry(audit_repo=repo))
    reg.ensure_schema()

    payload = b"champion-payload"
    fp = hashlib.sha256(payload).hexdigest()[:16]
    model_path = tmp_path / "model.pt"
    model_path.write_bytes(payload)

    _seed_champion(tmp_path / "audit.db", model_path, fp)

    class _Store:
        om = None
        audit = repo

    # The anchor raises only on MISMATCH; a match must return cleanly.
    _anchor_from(_Store(), model_path)


def _seed_champion(db_path: Path, model_path: Path, fingerprint: str) -> None:
    conn = sqlite3.connect(db_path, timeout=5.0)
    try:
        conn.execute(
            "INSERT INTO experience_model_registry "
            "(model_id, model_version, artifact_path, artifact_fingerprint, "
            " feature_schema_id, feature_dimension, registered_at, lifecycle_status) "
            "VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?)",
            (
                "primary_test",
                "v1",
                str(model_path),
                fingerprint,
                "scalp_v3",
                70,
                ModelStatus.CHAMPION.value,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_trust_anchor_rejects_mismatched_champion_on_sqlite(tmp_path: Path) -> None:
    """A governed champion whose fingerprint differs fails closed (P0-2)."""
    repo = _make_repo(tmp_path, sqlite=True)
    reg = ModelLifecycleRegistry(audit_repo=repo, model_registry=ModelRegistry(audit_repo=repo))
    reg.ensure_schema()

    model_path = tmp_path / "model.pt"
    model_path.write_bytes(b"on-disk-payload")
    governed = hashlib.sha256(b"different-payload").hexdigest()[:16]

    _seed_champion(tmp_path / "audit.db", model_path, governed)

    class _Store:
        om = None
        audit = repo

    from nexus_scalp.model_lifecycle.load_integrity import ArtifactIntegrityError

    with pytest.raises(ArtifactIntegrityError):
        _anchor_from(_Store(), model_path)


def test_ensure_schema_adds_every_extension_column_on_sqlite(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, sqlite=True)
    reg = ModelLifecycleRegistry(audit_repo=repo, model_registry=ModelRegistry(audit_repo=repo))
    reg.ensure_schema()
    cols = _columns_sqlite(tmp_path / "audit.db", "experience_model_registry")
    assert all(c in cols for c, _t in _EXTENSION_COLUMNS)
