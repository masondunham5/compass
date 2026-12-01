"""Settings -> Features: sections you don't use start hidden; your choices stick."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import core  # noqa: E402
import features  # noqa: E402


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA_DIR", tmp_path)
    monkeypatch.setattr(core, "DATABASE", tmp_path / "test.db")
    monkeypatch.setattr(core, "LEGACY_FILE", tmp_path / "missing.json")
    monkeypatch.setattr(core, "BACKUP_DIR", tmp_path / "backups")
    core.initialize()
    with core.connection() as connection:
        yield connection


def flags(db):
    return {f["key"]: f["on"] for f in features.listing(db)["features"]}


def test_empty_features_start_off_and_used_ones_on(db):
    start = flags(db)
    assert start["habits"] is True  # the built-in habits count as in use
    assert not any(on for key, on in start.items() if key != "habits")  # everything else is empty on a fresh install
    db.execute("INSERT INTO goals (kind, title, target, created_on) VALUES ('bodyweight', 'Cut', 180, '2026-11-30')")
    assert flags(db)["goals"] is True  # adding data turns it on (no choice made yet)
    features.set_many(db, {"goals": False})
    assert flags(db)["goals"] is False and not features.on(db, "goals")  # your choice wins
    features.set_many(db, {"races": True})
    assert flags(db)["races"] is True and flags(db)["goals"] is False  # choices are kept per feature
    with pytest.raises(ValueError):
        features.set_many(db, {"nope": True})


def test_features_api(db):
    client = TestClient(app.app)
    listing = client.get("/api/features").json()["features"]
    assert {f["key"] for f in listing} == set(features.FEATURES)
    changed = client.put("/api/features", json={"races": True}).json()["features"]
    assert next(f for f in changed if f["key"] == "races")["on"] is True
    assert client.put("/api/features", json={"bogus": True}).status_code == 400
