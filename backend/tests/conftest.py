"""Shared pytest fixtures using isolated temporary SQLite DB and storage directories."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def test_env(tmp_path_factory):
    base = tmp_path_factory.mktemp("molbench_test")
    db_path = base / "test.db"
    storage_dir = base / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ["STORAGE_DIR"] = str(storage_dir)
    os.environ["DEFAULT_AUTO_RETRAIN_THRESHOLD"] = "0"
    return base


@pytest.fixture()
def client(test_env):
    from app.config import get_settings

    get_settings.cache_clear()
    from app.database import Base, engine, init_db
    from app.main import app

    Base.metadata.drop_all(bind=engine)
    init_db()
    with TestClient(app) as test_client:
        yield test_client
