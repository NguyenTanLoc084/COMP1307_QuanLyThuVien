"""Shared pytest fixtures for isolated SQLite test databases."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.database import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient backed by a fresh seeded SQLite DB."""
    db_file = tmp_path / "test_library.db"
    monkeypatch.setenv("LIBRARY_DB_PATH", str(db_file))
    init_db(seed=True)
    with TestClient(app) as test_client:
        yield test_client
