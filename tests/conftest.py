"""Shared fixtures for kettle tests."""
import sqlite3
import tempfile
from pathlib import Path

import pytest

from kettle.db import init_db


@pytest.fixture
def db_path(tmp_path):
    """Provide a temporary database path."""
    return str(tmp_path / "test_kettle.db")


@pytest.fixture
def conn(db_path):
    """Provide an initialized DB connection."""
    c = init_db(db_path)
    yield c
    c.close()


@pytest.fixture
def api_client(db_path, monkeypatch):
    """Provide a FastAPI test client with isolated DB."""
    import kettle.db as db_mod

    monkeypatch.setattr(db_mod, "DEFAULT_DB", db_path)

    # Also patch the api module's _get_conn to use our db_path
    import kettle.api as api_mod

    def _patched_get_conn():
        return db_mod.get_connection(db_path)

    monkeypatch.setattr(api_mod, "_get_conn", _patched_get_conn)

    init_db(db_path)

    from fastapi.testclient import TestClient
    from kettle.api import app

    client = TestClient(app)
    yield client
