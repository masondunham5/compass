"""Activity-file parsing (CSV/TCX/GPX) and matching Garmin activities to planned sessions."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
import csv
import hashlib
import io
import math
import xml.etree.ElementTree as ET

def parse_number(value: Any) -> float | None:
    if value is None:
        return None
    match = re.search(r"-?[\d,.]+", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def parse_duration_minutes(value: Any) -> float | None:
    if value is None:
        return None
    numeric = parse_number(value)
    text = str(value).strip()
    if ":" not in text:
        return numeric
    try:
        pieces = [float(part) for part in text.split(":")]
        if len(pieces) == 3:
            return pieces[0] * 60 + pieces[1] + pieces[2] / 60
        if len(pieces) == 2:
            return pieces[0] + pieces[1] / 60
    except ValueError:
        return numeric
    return numeric


def parse_iso_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def activity_id(source: str, activity: dict[str, Any]) -> str:
    signature = "|".join(str(activity.get(key, "")) for key in ("activity_date", "activity_type", "title", "distance_miles", "duration_minutes"))
    return f"activity-{hashlib.sha256(f'{source}|{signature}'.encode()).hexdigest()[:20]}"


def point_distance_miles(one: tuple[float, float], two: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, one)
    lat2, lon2 = map(math.radians, two)
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(a))


def normalize_activity(payload: dict[str, Any], source: str) -> dict[str, Any] | None:
    activity_type = str(payload.get("activity_type") or "Activity").strip()
    title = str(payload.get("title") or activity_type).strip()
    activity_date = str(payload.get("activity_date") or "").strip()[:10]
    if not activity_date:
        return None
    item = {
        "activity_date": activity_date,
        "activity_type": activity_type,
        "title": title,
        "distance_miles": payload.get("distance_miles"),
        "duration_minutes": payload.get("duration_minutes"),
        "average_hr": payload.get("average_hr"),
        "max_hr": payload.get("max_hr"),
        "elevation_feet": payload.get("elevation_feet"),
        "details": payload.get("details", {}),
    }
    item["id"] = activity_id(source, item)
    return item


def parse_garmin_csv(text: str) -> list[dict[str, Any]]:
    rows = list(csv.DictReader(io.StringIO(text)))
    activities = []
    for row in rows:
        lowered = {str(key).lower().strip(): value for key, value in row.items()}
        raw_type = lowered.get("activity type") or lowered.get("type") or "Activity"
        if "run" not in str(raw_type).lower():
            continue
        raw_date = lowered.get("date") or lowered.get("activity date") or lowered.get("start time")
        parsed = parse_iso_time(raw_date)
        date_value = parsed.date().isoformat() if parsed else (str(raw_date or "")[:10])
        distance = parse_number(lowered.get("distance"))
        if distance and "km" in str(lowered.get("distance", "")).lower():
            distance *= 0.621371
        activities.append({
            "activity_date": date_value,
            "activity_type": "Run",
            "title": lowered.get("title") or lowered.get("activity name") or "Garmin run",
            "distance_miles": distance,
            "duration_minutes": parse_duration_minutes(lowered.get("time") or lowered.get("duration") or lowered.get("moving time")),
            "average_hr": parse_number(lowered.get("avg hr") or lowered.get("average heart rate")),
            "max_hr": parse_number(lowered.get("max hr") or lowered.get("maximum heart rate")),
            "elevation_feet": parse_number(lowered.get("elev gain") or lowered.get("elevation gain")),
            "details": {"source_row": row},
        })
    return activities


def parse_xml_activity(content: bytes, source: str) -> list[dict[str, Any]]:
    root = ET.fromstring(content)
    tag = root.tag.lower()
    points = []
    times, heart_rates = [], []
    distances = []
    for node in root.iter():
        local = node.tag.rsplit("}", 1)[-1]
        if local == "Trackpoint":
            lat = node.findtext(".//{*}LatitudeDegrees")
            lon = node.findtext(".//{*}LongitudeDegrees")
            if lat and lon:
                points.append((float(lat), float(lon)))
            timestamp = node.findtext(".//{*}Time")
            if timestamp:
                times.append(parse_iso_time(timestamp))
            distance = parse_number(node.findtext(".//{*}DistanceMeters"))
            if distance is not None:
                distances.append(distance)
            heart_rate = parse_number(node.findtext(".//{*}HeartRateBpm/{*}Value"))
            if heart_rate is not None:
                heart_rates.append(int(heart_rate))
    if not times:
        return []
    distance_miles = (max(distances) / 1609.344) if distances else sum(point_distance_miles(points[index - 1], point) for index, point in enumerate(points) if index)
    duration = (times[-1] - times[0]).total_seconds() / 60 if len(times) > 1 and times[0] and times[-1] else None
    return [{
        "activity_date": times[0].date().isoformat(), "activity_type": "Run", "title": f"Imported {source.upper()} run",
        "distance_miles": round(distance_miles, 2) if distance_miles else None,
        "duration_minutes": round(duration, 1) if duration else None,
        "average_hr": round(sum(heart_rates) / len(heart_rates)) if heart_rates else None,
        "max_hr": max(heart_rates) if heart_rates else None,
        "elevation_feet": None, "details": {"track_points": len(points)},
    }]


def garmin_activity_kind(activity_type: str) -> str | None:
    lowered = (activity_type or "").lower()
    if "run" in lowered:
        return "run"
    if "strength" in lowered:
        return "strength"
    return None


AUTO_SOURCE = "Garmin (matched automatically)"


def match_garmin_activities(db: sqlite3.Connection) -> int:
    """Pair each unlinked Garmin activity with a session.

    Runs: a planned run on the same day (else the day before/after) is marked completed with
    the watch's distance, time and heart rate; a run with no planned run becomes a new completed
    run session, so every run recorded on the watch is tracked.
    Strength: the watch can't tell chest day from leg day, so a strength activity never completes
    a planned workout; it is only linked to a strength session already completed in Compass that
    day (adding its duration/HR). Anything else stays as standalone history.
    """
    undo_auto_strength(db)
    today = date.today().isoformat()
    rows = db.execute(
        "SELECT * FROM imported_activities WHERE linked_session_id IS NULL AND source = 'Garmin API' AND activity_date <= ? ORDER BY activity_date, imported_at",
        (today,),
    ).fetchall()
    matched = 0
    # Pass 1 links same-day pairs for every activity; pass 2 lets leftovers take a planned
    # session shifted by one day, so a shifted activity never steals another day's match.
    leftovers = []
    for shifted, candidates in ((False, rows), (True, leftovers)):
        for activity in list(candidates):
            matched += _link_activity(db, activity, shifted, leftovers)
    for activity in leftovers:  # runs with no planned run nearby: record them as their own session
        if garmin_activity_kind(activity["activity_type"]) == "run" and not _linked(db, activity["id"]):
            matched += _create_run(db, activity)
    overwrite_matched_runs(db)
    return matched


def _clock(minutes: float) -> str:
    seconds = round(minutes * 60)
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


def _run_summary(miles: float | None, minutes: float | None, avg_hr: float | None, max_hr: float | None, climb: float | None, names: list[str]) -> str:
    parts = []
    if miles and minutes:
        parts.append(f"{miles:.2f} mi in {_clock(minutes)} ({_clock(minutes / miles)}/mi)")
    elif miles:
        parts.append(f"{miles:.2f} mi")
    elif minutes:
        parts.append(_clock(minutes))
    if avg_hr:
        parts.append(f"avg HR {round(avg_hr)}" + (f", max {round(max_hr)}" if max_hr else ""))
    if climb:
        parts.append(f"{round(climb)} ft climb")
    return f"From your Garmin ({', '.join(names)}): " + " · ".join(parts) + "."


def overwrite_matched_runs(db: sqlite3.Connection) -> int:
    """A planned run that a Garmin run matched shows what you actually ran: the watch's date,
    distance, time, pace and heart rate replace the plan's title, minutes and description.
    Two watch runs matched to one session are added together. Safe to run on every sync."""
    rows = db.execute(
        """SELECT a.* FROM imported_activities a JOIN sessions s ON s.id = a.linked_session_id
           WHERE a.source = 'Garmin API' AND s.kind = 'run' AND s.source != 'garmin'
           ORDER BY a.linked_session_id, a.activity_date, a.imported_at"""
    ).fetchall()
    by_session: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        if garmin_activity_kind(row["activity_type"]) == "run":
            by_session.setdefault(row["linked_session_id"], []).append(row)
    changed = 0
    for session_id, runs in by_session.items():
        miles = sum(r["distance_miles"] or 0 for r in runs) or None
        minutes = sum(r["duration_minutes"] or 0 for r in runs) or None
        timed = [(r["average_hr"], r["duration_minutes"] or 0) for r in runs if r["average_hr"]]
        weight = sum(m for _, m in timed)
        avg_hr = (sum(hr * m for hr, m in timed) / weight if weight else sum(hr for hr, _ in timed) / len(timed)) if timed else None
        max_hr = max((r["max_hr"] for r in runs if r["max_hr"]), default=None)
        climb = sum(r["elevation_feet"] or 0 for r in runs) or None
        title = f"Run · {miles:.1f} mi" if miles else "Run"
        description = _run_summary(miles, minutes, avg_hr, max_hr, climb, [r["title"] for r in runs])
        current = db.execute("SELECT session_date, title, minutes, description, workout_json FROM sessions WHERE id = ?", (session_id,)).fetchone()
        wanted = (runs[0]["activity_date"], title, max(1, round(minutes)) if minutes else current["minutes"], description, "[]")
        if tuple(current) == wanted:
            continue
        db.execute("UPDATE sessions SET session_date = ?, title = ?, minutes = ?, description = ?, workout_json = ? WHERE id = ?", (*wanted, session_id))
        changed += 1
    return changed


def _linked(db: sqlite3.Connection, activity_id: str) -> bool:
    row = db.execute("SELECT linked_session_id FROM imported_activities WHERE id = ?", (activity_id,)).fetchone()
    return bool(row and row[0])


def _activity_metrics(activity: sqlite3.Row) -> dict[str, Any]:
    metrics: dict[str, Any] = {"source": AUTO_SOURCE, "garmin_activity_id": activity["id"],
                               "duration_minutes": activity["duration_minutes"], "average_hr": activity["average_hr"], "max_hr": activity["max_hr"]}
    if activity["distance_miles"]:
        metrics["distance_miles"] = activity["distance_miles"]
        if activity["duration_minutes"]:
            metrics["pace_seconds_per_mile"] = round(activity["duration_minutes"] * 60 / activity["distance_miles"])
    return metrics


def _create_run(db: sqlite3.Connection, activity: sqlite3.Row) -> int:
    session_id = f"garmin-run-{activity['id']}"
    miles = activity["distance_miles"]
    minutes = round(activity["duration_minutes"] or 0) or 1
    title = f"Run · {miles:.1f} mi" if miles else "Run"
    db.execute(
        """INSERT OR IGNORE INTO sessions (id, session_date, kind, title, minutes, description, workout_json, status, locked, source)
           VALUES (?, ?, 'run', ?, ?, ?, '[]', 'completed', 0, 'garmin')""",
        (session_id, activity["activity_date"], title, minutes, f"Recorded on your Garmin ({activity['title']}); there was no planned run that day."),
    )
    db.execute(
        "INSERT INTO logs (session_id, completed_at, minutes, notes, metrics_json) VALUES (?, ?, ?, ?, ?)",
        (session_id, datetime.now().astimezone().isoformat(timespec="seconds"), minutes, "Added from a Garmin run.", json.dumps(_activity_metrics(activity))),
    )
    db.execute("UPDATE imported_activities SET linked_session_id = ? WHERE id = ?", (session_id, activity["id"]))
    return 1


def undo_auto_strength(db: sqlite3.Connection) -> int:
    """Older versions completed a planned strength session from any Garmin strength activity,
    which marked the wrong workout done (the watch only knows "strength"). Put those back to
    planned: a strength session whose completion came only from that automatic match (no sets
    were logged in Compass)."""
    rows = db.execute(
        """SELECT l.id AS log_id, s.id AS session_id FROM logs l JOIN sessions s ON s.id = l.session_id
           WHERE s.kind = 'strength' AND s.status = 'completed' AND l.metrics_json LIKE ?
             AND NOT EXISTS (SELECT 1 FROM set_logs x WHERE x.session_id = s.id)
             AND (SELECT COUNT(*) FROM logs y WHERE y.session_id = s.id) = 1""",
        (f'%"{AUTO_SOURCE}"%',),
    ).fetchall()
    for row in rows:
        db.execute("DELETE FROM logs WHERE id = ?", (row["log_id"],))
        db.execute("UPDATE sessions SET status = 'planned' WHERE id = ?", (row["session_id"],))
        db.execute("UPDATE imported_activities SET linked_session_id = NULL WHERE linked_session_id = ?", (row["session_id"],))
    return len(rows)


def _link_activity(db: sqlite3.Connection, activity: sqlite3.Row, shifted: bool, leftovers: list) -> int:
    kind = garmin_activity_kind(activity["activity_type"])
    if not kind:
        return 0
    if kind == "strength":
        if shifted:
            return 0
        session = db.execute(
            "SELECT * FROM sessions WHERE session_date = ? AND kind = 'strength' AND status = 'completed' ORDER BY title LIMIT 1",
            (activity["activity_date"],),
        ).fetchone()
        if not session:
            return 0  # never mark a planned lift done from the watch: it can't tell which workout it was
        db.execute("UPDATE imported_activities SET linked_session_id = ? WHERE id = ?", (session["id"], activity["id"]))
        return 1
    if not shifted:
        session = db.execute(
            """SELECT * FROM sessions WHERE session_date = ? AND kind = ? AND status IN ('planned', 'completed')
               ORDER BY CASE status WHEN 'completed' THEN 0 ELSE 1 END, title LIMIT 1""",
            (activity["activity_date"], kind),
        ).fetchone()
        if not session:
            leftovers.append(activity)
            return 0
    else:
        day = date.fromisoformat(activity["activity_date"])
        session = db.execute(
            """SELECT * FROM sessions s WHERE kind = ? AND status = 'planned' AND session_date IN (?, ?)
               AND NOT EXISTS (SELECT 1 FROM imported_activities a WHERE a.linked_session_id = s.id)
               ORDER BY session_date, title LIMIT 1""",
            (kind, (day - timedelta(days=1)).isoformat(), (day + timedelta(days=1)).isoformat()),
        ).fetchone()
        if not session:
            return 0
    if session["status"] == "planned":
        metrics = _activity_metrics(activity)
        note = f"Completed from a Garmin activity on {activity['activity_date']}." if shifted else "Completed from a Garmin activity on the same day."
        db.execute("UPDATE sessions SET status = 'completed' WHERE id = ?", (session["id"],))
        db.execute(
            "INSERT INTO logs (session_id, completed_at, minutes, notes, metrics_json) VALUES (?, ?, ?, ?, ?)",
            (session["id"], datetime.now().astimezone().isoformat(timespec="seconds"), round(activity["duration_minutes"] or session["minutes"]), note, json.dumps(metrics)),
        )
    db.execute("UPDATE imported_activities SET linked_session_id = ? WHERE id = ?", (session["id"], activity["id"]))
    return 1
