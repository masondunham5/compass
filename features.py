"""Optional sections you can turn off so the app only shows what you use (Settings -> Features).

A feature you haven't chosen yet is on when it already has data and off when it's empty, so a
new install starts lean and nothing you use disappears. Turning one off only hides it (and, for
travel, stops the planner adding travel time); no data is deleted.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

# key: (label, what it is, SQL that's true when you already use it)
FEATURES: dict[str, tuple[str, str, str]] = {
    "habits": ("Daily habits", "A habit checklist on Today.", "SELECT 1 WHERE 0"),  # off unless you turn it on: Today stays simple
    "goals": ("Goals", "Strength, bodyweight, mileage and VO₂ max goals in Progress.", "SELECT 1 FROM goals LIMIT 1"),
    "races": ("Race planning", "Race plans and their weekly mileage in Train.", "SELECT 1 FROM races LIMIT 1"),
    "body": ("Body & nutrition", "Measurements, weight trend and protein in Recovery.",
             "SELECT 1 FROM body_measurements UNION ALL SELECT 1 FROM daily_health WHERE protein_g IS NOT NULL OR water_l IS NOT NULL LIMIT 1"),
    "pain": ("Pain & injuries", "Log sore spots; workouts flag exercises that load them.", "SELECT 1 FROM pain_log LIMIT 1"),
    "records": ("Health records", "Blood pressure, labs, medications and visits (More).", "SELECT 1 FROM health_records LIMIT 1"),
    "travel": ("Travel between places", "The planner leaves time to drive between places (Settings → Places & travel).",
               "SELECT 1 FROM travel_times UNION ALL SELECT 1 FROM place_parking UNION ALL "
               "SELECT 1 FROM settings WHERE key IN ('lift_place_school', 'lift_place_break') AND value != '' LIMIT 1"),
}
SETTING = "features"


def _choices(db: sqlite3.Connection) -> dict[str, bool]:
    row = db.execute("SELECT value FROM settings WHERE key = ?", (SETTING,)).fetchone()
    try:
        data = json.loads(row[0]) if row else {}
    except ValueError:
        data = {}
    return {k: bool(v) for k, v in data.items() if k in FEATURES} if isinstance(data, dict) else {}


def _in_use(db: sqlite3.Connection, sql: str) -> bool:
    try:
        return db.execute(sql).fetchone() is not None
    except sqlite3.OperationalError:  # table not created yet
        return False


def on(db: sqlite3.Connection, key: str) -> bool:
    choice = _choices(db).get(key)
    return choice if choice is not None else _in_use(db, FEATURES[key][2])


def listing(db: sqlite3.Connection) -> dict[str, Any]:
    chosen = _choices(db)
    return {"features": [{"key": key, "label": label, "hint": hint, "on": chosen[key] if key in chosen else _in_use(db, sql)}
                         for key, (label, hint, sql) in FEATURES.items()]}


def set_many(db: sqlite3.Connection, changes: dict[str, bool]) -> dict[str, Any]:
    unknown = [k for k in changes if k not in FEATURES]
    if unknown:
        raise ValueError(f"Unknown feature: {unknown[0]}")
    merged = {**_choices(db), **{k: bool(v) for k, v in changes.items()}}
    db.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
               (SETTING, json.dumps(merged)))
    return listing(db)
