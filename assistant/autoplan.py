"""Auto-plan: Compass builds your days and puts them in your personal Outlook by itself.

Every run (the 30-minute background loop, at startup, and "Plan now"):
  1. Sync with Outlook first, so blocks you moved or deleted there are known (`outlook.adopt_outlook_edits`).
  2. Build the plan for today and tomorrow and accept every suggested block (routines, workouts,
     schoolwork, to-dos). Suggested *moves* of your own Outlook events are never applied
     automatically; they stay as suggestions in the Week view.
  3. Sync again so the new blocks appear in Outlook.
Days after tomorrow stay as suggestions (a rough plan) until they come within reach.
Turn it off in Settings -> Planning; everything then works like before (accept by hand).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from typing import Any

from assistant import outlook, planner

SETTING = "autoplan"
DAYS = 2  # today and tomorrow


def _get(db: sqlite3.Connection, key: str) -> str | None:
    row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def enabled(db: sqlite3.Connection) -> bool:
    return _get(db, SETTING) != "off"  # on unless you turn it off


def set_enabled(db: sqlite3.Connection, on: bool) -> dict[str, Any]:
    _put(db, SETTING, "on" if on else "off")
    return status(db)


def status(db: sqlite3.Connection) -> dict[str, Any]:
    return {"enabled": enabled(db), "last_run": _get(db, "autoplan_last_run"), "last_added": int(_get(db, "autoplan_last_added") or 0),
            "last_note": _get(db, "autoplan_last_note") or ""}


def _sync(db: sqlite3.Connection, transport: Any) -> dict[str, Any] | None:
    try:
        return outlook.sync(db, transport=transport)
    except outlook.OutlookError as error:
        db.rollback()
        _put(db, "outlook_last_error", str(error))
        return None


def run(db: sqlite3.Connection, now: datetime | None = None, transport: Any = None, force: bool = False, sync: bool = True) -> dict[str, Any]:
    """Plan today and tomorrow and write it to Outlook (sync=False: leave the Outlook push to the
    caller). Returns what changed."""
    if not enabled(db) and not force:
        return {"ran": False, "added": 0}
    now = now or datetime.now()
    connected = sync and outlook.status(db)["connected"]
    first = _sync(db, transport) if connected else None
    plan = planner.build(db, now.date(), DAYS, now)
    drafts = [block for day in plan["days"] for block in day["blocks"] if block["status"] == "draft" and block["kind"] != "move"]
    added = planner.accept(db, drafts) if drafts else 0
    db.commit()
    if added and connected:
        _sync(db, transport)
    notes = []
    if first:
        if first.get("moved_in_outlook"):
            notes.append(f"kept {first['moved_in_outlook']} block{'s' if first['moved_in_outlook'] != 1 else ''} you moved in Outlook")
        if first.get("removed_in_outlook"):
            notes.append(f"planned around {first['removed_in_outlook']} you deleted")
    _put(db, "autoplan_last_run", now.astimezone().isoformat(timespec="seconds"))
    _put(db, "autoplan_last_added", str(added))
    _put(db, "autoplan_last_note", "; ".join(notes))
    db.commit()
    return {"ran": True, "added": added, "warnings": plan["warnings"], "outlook": first, "through": (now.date() + timedelta(days=DAYS - 1)).isoformat()}


def run_quietly() -> dict[str, Any] | None:
    """For the background loop: never raises."""
    import core
    try:
        with core.connection() as db:
            return run(db)
    except Exception:  # noqa: BLE001 - the loop must keep going; the next run tries again
        return None
