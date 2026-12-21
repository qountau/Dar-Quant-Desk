"""Release-hardening contracts (critical-suite manifest entry).

These tests pin the guarantees a release build must never break: stable CLI
exit codes, the NEXUS_DATA_ROOT isolation seam, release directories derived
from one root (no stray absolute paths), exact declared dependency pins
(the DL-015 lesson: the runtime health check enforces requirements.txt pins),
and the single version source. No fixtures-as-broker-activity, no stubs.
"""
import importlib.metadata as md
import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_exit_codes_are_a_stable_release_contract():
    from nexus_scalp.release import exit_codes as ec

    assert ec.EXIT_OK == 0
    assert ec.EXIT_RUNTIME == 1
    assert ec.EXIT_USAGE == 2
    assert ec.EXIT_ENVIRONMENT == 3
    assert ec.EXIT_RELEASE == 4
    assert ec.EXIT_UPDATE == 5
    # every code has a name; names cover every code (CLI --json consumers)
    for code in (ec.EXIT_OK, ec.EXIT_RUNTIME, ec.EXIT_USAGE,
                 ec.EXIT_ENVIRONMENT, ec.EXIT_RELEASE, ec.EXIT_UPDATE):
        assert code in ec.EXIT_NAMES and isinstance(ec.EXIT_NAMES[code], str)


def test_app_and_data_roots_follow_the_per_user_home_layout(monkeypatch, tmp_path):
    """The per-user layout is the release contract: HOME-driven app root,
    data/config/logs/models/cache all under it — never the repo, never a
    hardcoded absolute path."""
    from nexus_scalp.release import paths as rpaths

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    app_root = Path(rpaths.app_data_root())
    assert app_root.is_relative_to(tmp_path), app_root
    assert Path(rpaths.get_data_root()).is_relative_to(app_root)
    for getter in (rpaths.get_logs_dir, rpaths.get_models_dir,
                   rpaths.get_cache_dir, rpaths.get_config_dir):
        d = Path(getter())
        assert d.is_relative_to(app_root), f"{getter.__name__} escaped the app root: {d}"


def test_nexus_data_root_env_seam_redirects_paper_state(monkeypatch, tmp_path):
    """NEXUS_DATA_ROOT is the sanctioned test-isolation seam (paper adapter
    _persist_path); conftest and the test recipes rely on it. Keep it real."""
    from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter

    monkeypatch.setenv("NEXUS_DATA_ROOT", str(tmp_path))
    adapter = PaperMT5Adapter(symbol="XAUUSD")
    p = adapter._persist_path()
    assert Path(p) == tmp_path / "paper_state.json"


def test_declared_dependency_pins_resolve_exactly():
    """DL-015 regression: /health's dependency-closure check enforces the
    EXACT pins from requirements.txt; drift is a release defect."""
    req = (REPO / "requirements.txt").read_text()
    pins = dict(re.findall(r"^([A-Za-z0-9_.\-]+)==([A-Za-z0-9_.+\-]+)\s*$", req, re.M))
    assert pins, "requirements.txt must declare exact pins"
    for name in ("fastapi", "feedparser", "pyarrow"):
        assert name in pins, f"{name} must be pinned"
        installed = md.version(name)
        assert installed == pins[name], (
            f"{name}: installed {installed} != declared pin {pins[name]}"
        )


def test_pyproject_is_the_single_version_source_and_parses():
    data = tomllib.loads((REPO / "pyproject.toml").read_text())
    version = data["project"]["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+([.\-+A-Za-z0-9]*)?", version), version
