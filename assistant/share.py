"""Your free time as text you can paste into an email or LinkedIn message.

Busy time is everything fixed (school and personal calendars, Outlook, your own events, work
shifts). Compass's own plan blocks (study, workouts, to-dos) are flexible and don't count unless
you ask, since the planner moves them around anything you book.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from assistant import availability

PAD = 15  # minutes kept clear before and after anything busy (travel, wrap-up)
ZONES = {"Eastern": "ET", "Central": "CT", "Mountain": "MT", "Pacific": "PT", "Alaska": "AKT", "Hawaii": "HT"}


def zone_label(now: datetime | None = None) -> str:
    name = (now or datetime.now().astimezone()).tzname() or ""
    return next((short for word, short in ZONES.items() if word in name), name)


def _clock(minutes: int, meridiem: bool = True) -> str:
    hour, minute = divmod(minutes, 60)
    text = f"{(hour % 12) or 12}:{minute:02d}"
    return f"{text} {'AM' if hour < 12 else 'PM'}" if meridiem else text


def time_range(start: int, end: int) -> str:
    """9:00–11:30 AM, or 10:00 AM–1:00 PM when it crosses noon."""
    if (start < 12 * 60) == (end < 12 * 60):  # both morning or both afternoon (12:00 itself is PM)
        return f"{_clock(start, False)}–{_clock(end)}"
    return f"{_clock(start)}–{_clock(end)}"


def free_windows(db: sqlite3.Connection, day: date, earliest: int, latest: int, min_minutes: int,
                 keep_plan: bool, not_before: int = 0) -> list[tuple[int, int]]:
    events = availability.fixed_events(db, day) + (availability.plan_items(db, day) if keep_plan else [])
    busy = availability._busy_blocks(events, day, 0, 24 * 60)
    padded = [(max(0, a - PAD), min(24 * 60, b + PAD)) for a, b in busy]
    lo = max(earliest, not_before)
    windows, cursor = [], lo
    for a, b in sorted(padded) + [(latest, latest)]:
        a = min(a, latest)
        start = -(-cursor // 15) * 15  # round inward to the quarter hour
        end = a // 15 * 15
        if end - start >= min_minutes:
            windows.append((start, end))
        cursor = max(cursor, b)
        if cursor >= latest:
            break
    return windows


def availability_text(db: sqlite3.Connection, *, start: date | None = None, days: int = 7, earliest: int = 9 * 60,
                      latest: int = 17 * 60, min_minutes: int = 30, weekends: bool = False, keep_plan: bool = False,
                      now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now().astimezone()
    first = start or now.date()
    lines, listed = [], []
    for offset in range(max(1, min(days, 31))):
        day = first + timedelta(days=offset)
        if not weekends and day.weekday() >= 5:
            continue
        # Today: only time that's still ahead, with an hour's notice.
        not_before = now.hour * 60 + now.minute + 60 if day == now.date() else 0
        windows = free_windows(db, day, earliest, latest, min_minutes, keep_plan, not_before)
        if not windows:
            continue
        label = f"{day:%a}, {day:%b} {day.day}"
        lines.append(f"• {label}: {', '.join(time_range(a, b) for a, b in windows)}")
        listed.append({"date": day.isoformat(), "label": label, "windows": [{"start": _clock(a), "end": _clock(b)} for a, b in windows]})
    zone = zone_label(now)
    if lines:
        text = f"Here are some times that work for me{f' ({zone})' if zone else ''}:\n" + "\n".join(lines) + "\n\nHappy to work around your schedule if none of these fit."
    else:
        text = "I don't have open time in that range. Could you suggest a few times that work for you?"
    return {"text": text, "days": listed, "zone": zone}
