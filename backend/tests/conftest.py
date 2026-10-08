"""Shared test config: auth is off by default so endpoint tests stay simple.

Tests that exercise the auth layer itself re-enable it explicitly via the
`enforced_auth` fixture.
"""
import os
import sys
from pathlib import Path

# before app.config is imported: keep test log lines out of data/kmrl.log
os.environ.setdefault("KMRL_LOG_FILE", "false")
os.environ.setdefault("KMRL_WARM_PIPELINE", "false")
# never let a test run unload the model a live demo is using
os.environ.setdefault("KMRL_MEMORY_WATCHDOG", "false")

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402


@pytest.fixture(autouse=True)
def _auth_off(monkeypatch):
    monkeypatch.setattr(settings, "require_auth", False)
    monkeypatch.setattr(settings, "watch_inbox", False)


@pytest.fixture()
def enforced_auth(monkeypatch, tmp_path):
    """Turn enforcement on, against a throwaway user DB with seeded users."""
    from app import store
    monkeypatch.setattr(settings, "require_auth", True)
    monkeypatch.setattr(settings, "auth_secret", "test-secret")
    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
