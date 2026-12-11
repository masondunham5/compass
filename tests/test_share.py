"""Availability as ready-to-send text (assistant/share.py)."""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assistant import availability, share  # noqa: E402

MON = date(2026, 12, 14)


def event(day: date, start: str, end: str, busy: bool = True) -> dict:
    return {"title": "x", "start": f"{day}T{start}", "end": f"{day}T{end}", "all_day": False, "busy": busy}


def test_free_time_becomes_a_message(monkeypatch):
    fixed = {MON: [event(MON, "10:00", "11:00"), event(MON, "13:00", "13:20", busy=False)],
             date(2026, 12, 15): [event(date(2026, 12, 15), "09:00", "17:00")]}
    plan = {MON: [event(MON, "14:00", "16:00")]}
    monkeypatch.setattr(availability, "fixed_events", lambda db, day: fixed.get(day, []))
    monkeypatch.setattr(availability, "plan_items", lambda db, day: plan.get(day, []))
    now = datetime(2026, 12, 13, 20, 0).astimezone()
    out = share.availability_text(None, start=MON, days=7, now=now)
    lines = out["text"].splitlines()
    assert lines[1] == "• Mon, Dec 14: 9:00–9:45 AM, 11:15 AM–5:00 PM"  # 15 min kept clear around the 10–11 meeting; free events don't count
    assert not any("Dec 15" in line for line in lines)  # fully booked
    assert not any("Sat" in line or "Sun" in line for line in lines)  # weekdays unless asked
    assert "Fri, Dec 18: 9:00 AM–5:00 PM" in out["text"]
    kept = share.availability_text(None, start=MON, days=1, keep_plan=True, now=now)["text"]
    assert "11:15 AM–1:45 PM, 4:15–5:00 PM" in kept  # Compass's own blocks count only when asked


def test_today_starts_an_hour_from_now_and_nothing_free_says_so(monkeypatch):
    monkeypatch.setattr(availability, "fixed_events", lambda db, day: [])
    now = datetime(2026, 12, 14, 15, 10).astimezone()
    out = share.availability_text(None, days=1, now=now)
    assert "Mon, Dec 14: 4:15–5:00 PM" in out["text"]
    late = datetime(2026, 12, 14, 16, 30).astimezone()
    assert "suggest a few times" in share.availability_text(None, days=1, now=late)["text"]


def test_time_ranges_read_naturally():
    assert share.time_range(9 * 60, 11 * 60 + 30) == "9:00–11:30 AM"
    assert share.time_range(10 * 60, 12 * 60) == "10:00 AM–12:00 PM"
    assert share.time_range(13 * 60, 15 * 60) == "1:00–3:00 PM"
