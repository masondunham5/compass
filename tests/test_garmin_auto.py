"""Automatic Garmin sync timing (garmin_auto.due) for the server's background loop."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import core  # noqa: E402
import garmin_auto  # noqa: E402

DAY = datetime(2026, 11, 30).astimezone().replace(hour=0)


def at(hour: int, minute: int = 0) -> datetime:
    return DAY.replace(hour=hour, minute=minute)


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA_DIR", tmp_path)
    monkeypatch.setattr(core, "DATABASE", tmp_path / "test.db")
    monkeypatch.setattr(core, "LEGACY_FILE", tmp_path / "missing.json")
    monkeypatch.setattr(core, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", "test-key")
    core.initialize()
    with core.connection() as connection:
        yield connection


def synced(db, when: datetime, status: str = "success") -> None:
    db.execute("INSERT INTO garmin_sync_log (started_at, status, message) VALUES (?, ?, '')", (when.isoformat(timespec="seconds"), status))


def sleep_for(db, day: str) -> None:
    db.execute("INSERT INTO garmin_daily_metrics (calendar_date, sleep_seconds, synced_at) VALUES (?, 27000, ?)", (day, day))


def test_needs_a_key_and_waking_hours(db, monkeypatch):
    assert garmin_auto.due(db, at(9))  # never synced
    assert not garmin_auto.due(db, at(3))  # overnight
    assert not garmin_auto.due(db, at(23, 30))
    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    assert not garmin_auto.due(db, at(9))


def test_mornings_check_every_half_hour_until_sleep_arrives(db):
    synced(db, at(7))
    assert garmin_auto.due(db, at(7, 30))  # no sleep for today yet
    sleep_for(db, DAY.date().isoformat())
    assert not garmin_auto.due(db, at(7, 30))  # sleep is in: back to every 2 hours
    assert garmin_auto.due(db, at(9))


def test_afternoons_every_two_hours(db):
    sleep_for(db, DAY.date().isoformat())
    synced(db, at(13))
    assert not garmin_auto.due(db, at(14, 30))
    assert garmin_auto.due(db, at(14, 58))  # a loop turn a couple of minutes early still counts


def test_skips_while_a_sync_is_running_unless_it_is_stuck(db):
    synced(db, at(15), status="running")
    assert not garmin_auto.due(db, at(15, 30))
    assert garmin_auto.due(db, at(15) + timedelta(hours=2))  # stale "running" row from a crash


def test_first_sync_backfills_two_weeks(db, monkeypatch):
    assert garmin_auto.days_to_sync(db) == 14
    sleep_for(db, DAY.date().isoformat())
    assert garmin_auto.days_to_sync(db) == 2
    monkeypatch.setenv("GARMIN_SYNC_DAYS", "40")
    assert garmin_auto.days_to_sync(db) == 7


def test_sync_button_runs_in_the_background_and_reports_back(db, monkeypatch):
    """The phone can lock mid-sync: the server finishes on its own and the page polls for the result."""
    import threading
    import time

    from fastapi.testclient import TestClient

    import app
    import garmin_sync

    release = threading.Event()
    calls = []

    def fake_run_sync(days):
        calls.append(days)
        release.wait(5)
        return {"status": "success", "metrics_updated": days, "activities_imported": 1}

    monkeypatch.setattr(garmin_sync, "run_sync", fake_run_sync)
    client = TestClient(app.app)
    started = client.post("/api/garmin/sync").json()
    assert started["running"] is True and started["mode"] == "sync"
    assert client.post("/api/garmin/sync").json()["running"] is True  # a second tap watches the same job
    release.set()
    for _ in range(50):
        job = client.get("/api/garmin/sync/job").json()
        if not job["running"]:
            break
        time.sleep(0.05)
    assert job["running"] is False and job["result"]["days_synced"] == 14 and job["error"] is None  # first sync: two weeks
    assert calls == [14]

    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    refused = client.post("/api/garmin/sync")
    assert refused.status_code == 400 and ".env" in refused.json()["detail"]
