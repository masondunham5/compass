"""Routines: recurring things Compass places in your day (meals, job applications, reading…).

Each routine has a length, the weekdays it happens on, and a time window it must fit in
("Apply to jobs, 60 min, weekdays, 9:00–12:00"). The planner puts it at the first free spot in
that window (`planner.build`, before workouts and schoolwork). A routine block deleted in Outlook
is skipped for that day only.

Lunch and dinner are added once as defaults so every day keeps time to eat; edit or remove them.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import date, datetime
from typing import Any

DEFAULTS = (  # title, minutes, days (Mon=0), window
    ("Lunch", 30, "0123456", 11 * 60 + 30, 13 * 60 + 30),
    ("Dinner", 45, "0123456", 17 * 60 + 30, 19 * 60 + 30),
)


def ensure_schema(db: sqlite3.Connection) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS routines (
               id TEXT PRIMARY KEY, title TEXT NOT NULL, minutes INTEGER NOT NULL, days TEXT NOT NULL,
               window_start INTEGER NOT NULL, window_end INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1,
               created_at TEXT NOT NULL)"""
    )
    seeded = db.execute("SELECT 1 FROM settings WHERE key = 'routines_seeded'").fetchone()
    if not seeded:
        for title, minutes, days, start, end in DEFAULTS:
            _insert(db, title, minutes, days, start, end)
        db.execute("INSERT INTO settings (key, value) VALUES ('routines_seeded', '1')")


def _insert(db: sqlite3.Connection, title: str, minutes: int, days: str, start: int, end: int) -> str:
    routine_id = uuid.uuid4().hex[:10]
    db.execute("INSERT INTO routines (id, title, minutes, days, window_start, window_end, active, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
               (routine_id, title, minutes, days, start, end, datetime.now().astimezone().isoformat(timespec="seconds")))
    return routine_id


def _check(title: str, minutes: int, days: str, start: int, end: int) -> None:
    if not title.strip():
        raise ValueError("Give the routine a name.")
    if not 5 <= minutes <= 8 * 60:
        raise ValueError("A routine should be 5 minutes to 8 hours long.")
    if not days or any(ch not in "0123456" for ch in days):
        raise ValueError("Pick at least one day.")
    if not (0 <= start < end <= 24 * 60):
        raise ValueError("The time window must end after it starts.")
    if end - start < minutes:
        raise ValueError("The time window is shorter than the routine.")


def _row(row: sqlite3.Row) -> dict[str, Any]:
    out = dict(row)
    out["active"] = bool(out["active"])
    return out


def list_routines(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return [_row(r) for r in db.execute("SELECT * FROM routines ORDER BY window_start, title")]


def add(db: sqlite3.Connection, title: str, minutes: int, days: str, window_start: int, window_end: int) -> dict[str, Any]:
    days = "".join(sorted(set(days)))
    _check(title, minutes, days, window_start, window_end)
    routine_id = _insert(db, title.strip()[:80], minutes, days, window_start, window_end)
    return _row(db.execute("SELECT * FROM routines WHERE id = ?", (routine_id,)).fetchone())


def update(db: sqlite3.Connection, routine_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    row = db.execute("SELECT * FROM routines WHERE id = ?", (routine_id,)).fetchone()
    if not row:
        raise KeyError(routine_id)
    merged = {**dict(row), **{k: v for k, v in changes.items() if v is not None}}
    merged["days"] = "".join(sorted(set(str(merged["days"]))))
    _check(merged["title"], int(merged["minutes"]), merged["days"], int(merged["window_start"]), int(merged["window_end"]))
    db.execute("UPDATE routines SET title = ?, minutes = ?, days = ?, window_start = ?, window_end = ?, active = ? WHERE id = ?",
               (merged["title"].strip()[:80], int(merged["minutes"]), merged["days"], int(merged["window_start"]), int(merged["window_end"]),
                int(bool(merged["active"])), routine_id))
    # Upcoming blocks of this routine are re-placed with the new settings (past ones stay as they were).
    db.execute("DELETE FROM plan_blocks WHERE kind = 'routine' AND ref LIKE ? AND block_date >= ? AND outcome = ''",
               (f"{routine_id}:%", date.today().isoformat()))
    return _row(db.execute("SELECT * FROM routines WHERE id = ?", (routine_id,)).fetchone())


def delete(db: sqlite3.Connection, routine_id: str) -> bool:
    gone = db.execute("DELETE FROM routines WHERE id = ?", (routine_id,)).rowcount > 0
    db.execute("DELETE FROM plan_blocks WHERE kind = 'routine' AND ref LIKE ? AND block_date >= ? AND outcome = ''",
               (f"{routine_id}:%", date.today().isoformat()))
    return gone


def due_on(db: sqlite3.Connection, day: date) -> list[dict[str, Any]]:
    """Active routines that happen on `day`, narrowest window first (hardest to fit goes first)."""
    weekday = str(day.weekday())
    rows = [r for r in list_routines(db) if r["active"] and weekday in r["days"]]
    return sorted(rows, key=lambda r: (r["window_end"] - r["window_start"] - r["minutes"], r["window_start"]))
