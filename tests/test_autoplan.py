"""Routines, auto-plan (Compass builds the days itself) and blocks dismissed in Outlook or Compass."""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import core  # noqa: E402
from assistant import autoplan, events, planner, routines  # noqa: E402

TODAY = date.today()
NOW = datetime.combine(TODAY, datetime.min.time()).replace(hour=7)


def d(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture()
def db(tmp_path, monkeypatch):
    empty = tmp_path / "school_todo"
    empty.mkdir()
    (empty / "app.py").write_text("ITEMS = []\nESTIMATE_MINUTES = {}\n", encoding="utf-8")
    monkeypatch.setenv("SCHOOL_TODO_APP", str(empty / "app.py"))
    monkeypatch.setenv("SCHOOL_TODO_DATA", str(tmp_path / "school_data"))
    monkeypatch.setattr(core, "DATA_DIR", tmp_path)
    monkeypatch.setattr(core, "DATABASE", tmp_path / "test.db")
    monkeypatch.setattr(core, "LEGACY_FILE", tmp_path / "missing.json")
    monkeypatch.setattr(core, "BACKUP_DIR", tmp_path / "backups")
    core.initialize()
    with core.connection() as connection:
        yield connection


def blocks_of(plan, kind=None):
    return [b for day in plan["days"] for b in day["blocks"] if kind is None or b["kind"] == kind]


def test_lunch_and_dinner_come_built_in_and_are_seeded_once(db):
    assert [r["title"] for r in routines.list_routines(db)] == ["Lunch", "Dinner"]
    routines.delete(db, routines.list_routines(db)[0]["id"])
    routines.ensure_schema(db)  # a restart doesn't bring Lunch back
    assert [r["title"] for r in routines.list_routines(db)] == ["Dinner"]


def test_routines_land_inside_their_window_on_their_days(db):
    jobs = routines.add(db, "Apply to jobs", 60, "01234", 9 * 60, 12 * 60)
    plan = planner.build(db, TODAY, 7, now=NOW)
    placed = [b for b in blocks_of(plan, "routine") if b["title"] == "Apply to jobs"]
    weekdays = [day for day in range(7) if (TODAY + timedelta(days=day)).weekday() < 5]
    assert sorted(b["block_date"] for b in placed) == sorted(d(day) for day in weekdays)  # once per weekday
    assert all(9 * 60 <= b["start"] and b["end"] <= 12 * 60 for b in placed)
    lunches = [b for b in blocks_of(plan, "routine") if b["title"] == "Lunch"]
    assert len(lunches) == 7 and all(11 * 60 + 30 <= b["start"] and b["end"] <= 13 * 60 + 30 for b in lunches)
    with pytest.raises(ValueError):
        routines.add(db, "Too long", 90, "0", 9 * 60, 10 * 60)  # window shorter than the routine
    assert jobs["days"] == "01234"


def test_breathing_room_free_evening_and_lighter_sunday(db):
    for n in range(6):
        events.add_todo(db, {"title": f"Chore {n}", "minutes": 90})
    plan = planner.build(db, TODAY, 7, now=NOW)
    non_routine = [b for b in blocks_of(plan) if b["kind"] != "routine"]
    assert all(b["end"] <= planner.SETTINGS["day_end"] for b in non_routine)  # an hour free before 10:30
    for day in plan["days"]:
        todo = sum(b["end"] - b["start"] for b in day["blocks"] if b["kind"] == "task")
        weekday = date.fromisoformat(day["date"]).weekday()
        assert todo <= (60 if weekday == 6 else 120)
    ordered = sorted(blocks_of(plan), key=lambda b: (b["block_date"], b["start"]))
    for a, b in zip(ordered, ordered[1:]):
        if a["block_date"] == b["block_date"]:
            assert b["start"] - a["end"] >= planner.SETTINGS["gap"]  # buffers between blocks


def test_autoplan_accepts_today_and_tomorrow_only_and_is_idempotent(db):
    events.add_todo(db, {"title": "Email advisor", "minutes": 30})
    result = autoplan.run(db, now=NOW)
    assert result["ran"] and result["added"] > 0
    dates = {row[0] for row in db.execute("SELECT block_date FROM plan_blocks")}
    assert dates <= {d(0), d(1)} and d(1) in dates
    assert autoplan.run(db, now=NOW)["added"] == 0  # nothing new to place
    plan = planner.build(db, TODAY, 4, now=NOW)
    assert any(b["status"] == "draft" and b["block_date"] == d(3) for b in blocks_of(plan))  # later days stay suggestions

    autoplan.set_enabled(db, False)
    assert autoplan.run(db, now=NOW)["ran"] is False
    assert autoplan.run(db, now=NOW, force=True)["ran"] is True  # "Plan now" works even when it's off


def test_a_dismissed_routine_stays_gone_but_dismissed_work_is_replanned(db):
    events.add_todo(db, {"title": "Email advisor", "minutes": 30, "due_date": d(1)})
    autoplan.run(db, now=NOW)
    lunch = db.execute("SELECT id FROM plan_blocks WHERE kind = 'routine' AND title = 'Lunch' AND block_date = ?", (d(1),)).fetchone()[0]
    task = db.execute("SELECT id, block_date, start FROM plan_blocks WHERE kind = 'task'").fetchone()
    planner.unaccept(db, lunch)       # removed in Compass (same as deleting it in Outlook)
    planner.unaccept(db, task["id"])
    assert db.execute("SELECT outcome FROM plan_blocks WHERE id = ?", (lunch,)).fetchone()[0] == "dismissed"
    autoplan.run(db, now=NOW)
    lunches = db.execute("SELECT COUNT(*) FROM plan_blocks WHERE kind = 'routine' AND title = 'Lunch' AND block_date = ? AND outcome = ''", (d(1),)).fetchone()[0]
    assert lunches == 0  # not put back that day
    redo = db.execute("SELECT block_date, start FROM plan_blocks WHERE kind = 'task' AND outcome = ''").fetchall()
    assert len(redo) == 1 and tuple(redo[0]) != (task["block_date"], task["start"])  # planned again, somewhere else
    plan = planner.build(db, TODAY, 2, now=NOW)
    assert all(b["id"] != lunch for b in blocks_of(plan))  # dismissed blocks don't show


def test_routine_and_autoplan_api(db):
    client = TestClient(app.app)
    bad = client.post("/api/assistant/routines", json={"title": "Read", "minutes": 60, "days": "0", "window_start": 600, "window_end": 630})
    assert bad.status_code == 400 and "shorter" in bad.json()["detail"]
    made = client.post("/api/assistant/routines", json={"title": "Read", "minutes": 30, "days": "06", "window_start": 20 * 60, "window_end": 22 * 60})
    assert made.status_code == 200
    rid = made.json()["routine"]["id"]
    listing = client.get("/api/assistant/routines").json()
    assert "Read" in [r["title"] for r in listing["routines"]] and listing["autoplan"]["enabled"] is True
    assert client.patch(f"/api/assistant/routines/{rid}", json={"active": False}).json()["routine"]["active"] is False
    assert client.delete(f"/api/assistant/routines/{rid}").status_code == 200
    assert client.put("/api/assistant/autoplan", json={"enabled": False}).json()["enabled"] is False
    ran = client.post("/api/assistant/autoplan/run").json()
    assert ran["ran"] is True and ran["autoplan"]["last_run"]
