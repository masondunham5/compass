"""Automatic Garmin sync from the server's 30-minute background loop (no Task Scheduler needed).

- Mornings (before noon) until last night's sleep has arrived: every 30 minutes, so readiness is
  current soon after your watch syncs to the Garmin Connect app.
- Otherwise every 2 hours, from 6 AM to 11 PM (nothing overnight).
- Only when a Garmin key is configured; never while another sync is running.
Each sync refreshes the last `GARMIN_SYNC_DAYS` days (default 2, at most 7), the same as "Sync now".
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta
from typing import Any

FIRST_HOUR = 6
LAST_HOUR = 23              # no syncs from 11 PM until 6 AM
MORNING_UNTIL = 12          # chase last night's sleep until noon
MORNING_EVERY = timedelta(minutes=30)
EVERY = timedelta(hours=2)
SLACK = timedelta(minutes=3)  # the loop runs every 30 min; don't miss a turn by a few seconds
STUCK = timedelta(hours=1)    # a "running" sync older than this crashed; ignore it


def configured() -> bool:
    return bool(os.getenv("GARMIN_PERSONAL_API_KEY", "").strip())


def _sleep_in(db: sqlite3.Connection, day: str) -> bool:
    try:
        row = db.execute("SELECT sleep_seconds FROM garmin_daily_metrics WHERE calendar_date = ?", (day,)).fetchone()
    except sqlite3.OperationalError:
        return False
    return bool(row and row[0])


def due(db: sqlite3.Connection, now: datetime | None = None) -> bool:
    """Whether the background loop should sync Garmin now."""
    now = now or datetime.now().astimezone()
    if now.tzinfo is None:
        now = now.astimezone()
    if not configured() or not FIRST_HOUR <= now.hour < LAST_HOUR:
        return False
    try:
        last = db.execute("SELECT started_at, status FROM garmin_sync_log ORDER BY id DESC LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        return True
    if not last:
        return True
    try:
        started = datetime.fromisoformat(last[0])
    except (TypeError, ValueError):
        return True
    if started.tzinfo is None:
        started = started.astimezone()
    age = now - started
    if last[1] == "running" and age < STUCK:
        return False
    morning = now.hour < MORNING_UNTIL and not _sleep_in(db, now.date().isoformat())
    return age >= (MORNING_EVERY if morning else EVERY) - SLACK


def days_to_sync(db: sqlite3.Connection) -> int:
    has_history = db.execute("SELECT 1 FROM garmin_daily_metrics LIMIT 1").fetchone() is not None
    try:
        regular = max(1, min(int(os.getenv("GARMIN_SYNC_DAYS", "2")), 7))
    except ValueError:
        regular = 2
    return regular if has_history else 14


def run_if_due(now: datetime | None = None) -> dict[str, Any] | None:
    """For the background loop: sync when due. Never raises; failures land in garmin_sync_log."""
    import core
    try:
        with core.connection() as db:
            if not due(db, now):
                return None
            days = days_to_sync(db)
        from garmin_sync import run_sync
        return run_sync(days=days)
    except Exception:  # noqa: BLE001 - the loop must keep going; the next turn tries again
        return None
