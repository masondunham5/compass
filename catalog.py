"""Exercise catalog and run workout types.

The catalog is a static list of common gym exercises, merged at query time with
every exercise in the lifting log, so anything you have done is searchable and
ranked by how often you do it.
"""

from __future__ import annotations

import re
from typing import Any

# (name, muscle group, equipment, type) — type sets the default prescription.
EXERCISES: list[tuple[str, str, str, str]] = [
    # Chest
    ("Barbell Bench Press", "Chest", "Barbell", "compound"),
    ("Incline Barbell Press", "Chest", "Barbell", "compound"),
    ("Close Grip Bench Press", "Triceps", "Barbell", "compound"),
    ("Dumbbell Bench Press", "Chest", "Dumbbell", "compound"),
    ("Incline Dumbbell Press", "Chest", "Dumbbell", "compound"),
    ("Dumbbell Floor Press", "Chest", "Dumbbell", "compound"),
    ("Smith Incline Press", "Chest", "Smith machine", "compound"),
    ("Smith Close Grip Bench Press", "Triceps", "Smith machine", "compound"),
    ("Machine Chest Press", "Chest", "Machine", "compound"),
    ("Weighted Dips", "Chest", "Bodyweight", "compound"),
    ("Push-up", "Chest", "Bodyweight", "compound"),
    ("Pec Dec Fly", "Chest", "Machine", "isolation"),
    ("Cable Fly", "Chest", "Cable", "isolation"),
    ("Low To High Cable Fly", "Chest", "Cable", "isolation"),
    ("Dumbbell Fly", "Chest", "Dumbbell", "isolation"),
    # Shoulders
    ("Barbell Overhead Press", "Shoulders", "Barbell", "compound"),
    ("Standing Push Press", "Shoulders", "Barbell", "compound"),
    ("Seated Dumbbell Shoulder Press", "Shoulders", "Dumbbell", "compound"),
    ("Standing Dumbbell Shoulder Press", "Shoulders", "Dumbbell", "compound"),
    ("Smith Seated Overhead Press", "Shoulders", "Smith machine", "compound"),
    ("Machine Shoulder Press", "Shoulders", "Machine", "compound"),
    ("Arnold Press", "Shoulders", "Dumbbell", "compound"),
    ("Cable Lateral Raise", "Shoulders", "Cable", "isolation"),
    ("Dumbbell Lateral Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Machine Lateral Raise", "Shoulders", "Machine", "isolation"),
    ("Rear-Delt Fly", "Shoulders", "Dumbbell", "isolation"),
    ("Reverse Pec Dec", "Shoulders", "Machine", "isolation"),
    ("Face Pull", "Shoulders", "Cable", "isolation"),
    ("Front Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Upright Row", "Shoulders", "Cable", "isolation"),
    ("Shrug", "Back", "Dumbbell", "isolation"),
    # Triceps
    ("Rope Pushdown", "Triceps", "Cable", "isolation"),
    ("V-Grip Pushdown", "Triceps", "Cable", "isolation"),
    ("Straight Bar Pushdown", "Triceps", "Cable", "isolation"),
    ("Overhead Cable Tricep Extension", "Triceps", "Cable", "isolation"),
    ("Tricep Extension", "Triceps", "Cable", "isolation"),
    ("EZ Bar Skull Crusher", "Triceps", "EZ bar", "isolation"),
    ("Dumbbell Skull Crusher", "Triceps", "Dumbbell", "isolation"),
    ("Single-Arm Cable Extension", "Triceps", "Cable", "isolation"),
    # Back
    ("Lat Pulldown", "Back", "Cable", "compound"),
    ("Close Grip Lat Pulldown", "Back", "Cable", "compound"),
    ("Pull-up", "Back", "Bodyweight", "compound"),
    ("Chin-up", "Back", "Bodyweight", "compound"),
    ("Assisted Pull-up", "Back", "Machine", "compound"),
    ("Seated Row", "Back", "Cable", "compound"),
    ("Chest-Supported Row", "Back", "Machine", "compound"),
    ("Barbell Row", "Back", "Barbell", "compound"),
    ("Dumbbell Single Arm Row", "Back", "Dumbbell", "compound"),
    ("T-Bar Row", "Back", "Barbell", "compound"),
    ("Machine Row", "Back", "Machine", "compound"),
    ("Straight-Arm Pulldown", "Back", "Cable", "isolation"),
    ("Single-Arm Cable Row", "Back", "Cable", "compound"),
    ("Back Extension", "Back", "Bodyweight", "isolation"),
    # Biceps
    ("Dumbbell Curl", "Biceps", "Dumbbell", "isolation"),
    ("Hammer Curl", "Biceps", "Dumbbell", "isolation"),
    ("Reverse Dumbbell Curl", "Biceps", "Dumbbell", "isolation"),
    ("Incline Dumbbell Curl", "Biceps", "Dumbbell", "isolation"),
    ("Curl Bar Curl", "Biceps", "EZ bar", "isolation"),
    ("Barbell Curl", "Biceps", "Barbell", "isolation"),
    ("Cable Curl", "Biceps", "Cable", "isolation"),
    ("Preacher Curl", "Biceps", "Machine", "isolation"),
    ("Concentration Curl", "Biceps", "Dumbbell", "isolation"),
    # Legs
    ("Back Squat", "Legs", "Barbell", "compound"),
    ("Front Squat", "Legs", "Barbell", "compound"),
    ("Pendulum Squat", "Legs", "Machine", "compound"),
    ("Hack Squat", "Legs", "Machine", "compound"),
    ("Leg Press", "Legs", "Machine", "compound"),
    ("Goblet Squat", "Legs", "Dumbbell", "compound"),
    ("Side Squat", "Legs", "Dumbbell", "compound"),
    ("Walking Lunge", "Legs", "Dumbbell", "compound"),
    ("Reverse Lunge", "Legs", "Dumbbell", "compound"),
    ("Step-up", "Legs", "Dumbbell", "compound"),
    ("Leg Extension", "Legs", "Machine", "isolation"),
    ("Lying Hamstring Curl", "Hamstrings", "Machine", "isolation"),
    ("Seated Hamstring Curl", "Hamstrings", "Machine", "isolation"),
    ("Romanian Deadlift", "Hamstrings", "Barbell", "compound"),
    ("Dumbbell Romanian Deadlift", "Hamstrings", "Dumbbell", "compound"),
    ("Deadlift", "Hamstrings", "Barbell", "compound"),
    ("Trap-Bar Deadlift", "Hamstrings", "Trap bar", "compound"),
    ("Hip Thrust", "Glutes", "Barbell", "compound"),
    ("Glute Bridge", "Glutes", "Bodyweight", "isolation"),
    ("Hip Abduction", "Glutes", "Machine", "isolation"),
    ("Standing Calf Raise", "Calves", "Machine", "isolation"),
    ("Seated Calf Raise", "Calves", "Machine", "isolation"),
    # Core
    ("Cable Crunch", "Core", "Cable", "core"),
    ("Russian Twist", "Core", "Dumbbell", "core"),
    ("Hanging Leg Raise", "Core", "Bodyweight", "core"),
    ("Plank", "Core", "Bodyweight", "core"),
    ("Ab Wheel Rollout", "Core", "Bodyweight", "core"),
    ("Pallof Press", "Core", "Cable", "core"),
    ("Dead Bug", "Core", "Bodyweight", "core"),
    # ---- more choices (added Dec 2026)
    # Chest
    ("Decline Barbell Bench Press", "Chest", "Barbell", "compound"),
    ("Decline Dumbbell Press", "Chest", "Dumbbell", "compound"),
    ("Smith Flat Bench Press", "Chest", "Smith machine", "compound"),
    ("Incline Machine Press", "Chest", "Machine", "compound"),
    ("Hammer Strength Chest Press", "Chest", "Machine", "compound"),
    ("Chest Dip", "Chest", "Bodyweight", "compound"),
    ("Deficit Push-up", "Chest", "Bodyweight", "compound"),
    ("Incline Dumbbell Fly", "Chest", "Dumbbell", "isolation"),
    ("High To Low Cable Fly", "Chest", "Cable", "isolation"),
    ("Single-Arm Cable Fly", "Chest", "Cable", "isolation"),
    ("Svend Press", "Chest", "Plate", "isolation"),
    # Shoulders
    ("Seated Barbell Overhead Press", "Shoulders", "Barbell", "compound"),
    ("Landmine Press", "Shoulders", "Barbell", "compound"),
    ("Single-Arm Dumbbell Shoulder Press", "Shoulders", "Dumbbell", "compound"),
    ("Single-Arm Cable Lateral Raise", "Shoulders", "Cable", "isolation"),
    ("Lean-Away Lateral Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Seated Dumbbell Lateral Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Cable Front Raise", "Shoulders", "Cable", "isolation"),
    ("Plate Front Raise", "Shoulders", "Plate", "isolation"),
    ("Cable Rear-Delt Fly", "Shoulders", "Cable", "isolation"),
    ("Bent-Over Rear-Delt Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Dumbbell Upright Row", "Shoulders", "Dumbbell", "isolation"),
    ("Y-Raise", "Shoulders", "Dumbbell", "isolation"),
    ("Barbell Shrug", "Back", "Barbell", "isolation"),
    ("Smith Shrug", "Back", "Smith machine", "isolation"),
    # Triceps
    ("Tricep Bench Dip", "Triceps", "Bodyweight", "compound"),
    ("Tricep Dip Machine", "Triceps", "Machine", "compound"),
    ("Diamond Push-up", "Triceps", "Bodyweight", "compound"),
    ("JM Press", "Triceps", "Barbell", "compound"),
    ("Overhead Dumbbell Tricep Extension", "Triceps", "Dumbbell", "isolation"),
    ("EZ Bar Overhead Extension", "Triceps", "EZ bar", "isolation"),
    ("Cross-Body Cable Extension", "Triceps", "Cable", "isolation"),
    ("Reverse Grip Pushdown", "Triceps", "Cable", "isolation"),
    ("Dumbbell Kickback", "Triceps", "Dumbbell", "isolation"),
    ("Cable Kickback", "Triceps", "Cable", "isolation"),
    ("Machine Tricep Extension", "Triceps", "Machine", "isolation"),
    # Back
    ("Wide Grip Lat Pulldown", "Back", "Cable", "compound"),
    ("Neutral Grip Lat Pulldown", "Back", "Cable", "compound"),
    ("Single-Arm Lat Pulldown", "Back", "Cable", "compound"),
    ("Machine Lat Pulldown", "Back", "Machine", "compound"),
    ("Weighted Pull-up", "Back", "Bodyweight", "compound"),
    ("Neutral Grip Pull-up", "Back", "Bodyweight", "compound"),
    ("Inverted Row", "Back", "Bodyweight", "compound"),
    ("Pendlay Row", "Back", "Barbell", "compound"),
    ("Yates Row", "Back", "Barbell", "compound"),
    ("Seal Row", "Back", "Barbell", "compound"),
    ("Meadows Row", "Back", "Barbell", "compound"),
    ("Chest-Supported Dumbbell Row", "Back", "Dumbbell", "compound"),
    ("Kroc Row", "Back", "Dumbbell", "compound"),
    ("Wide Grip Seated Row", "Back", "Cable", "compound"),
    ("Hammer Strength Row", "Back", "Machine", "compound"),
    ("Rack Pull", "Back", "Barbell", "compound"),
    ("Dumbbell Pullover", "Back", "Dumbbell", "isolation"),
    ("Cable Pullover", "Back", "Cable", "isolation"),
    ("Machine Pullover", "Back", "Machine", "isolation"),
    ("Good Morning", "Hamstrings", "Barbell", "compound"),
    ("Reverse Hyperextension", "Glutes", "Machine", "isolation"),
    # Biceps & forearms
    ("Bayesian Cable Curl", "Biceps", "Cable", "isolation"),
    ("Rope Hammer Curl", "Biceps", "Cable", "isolation"),
    ("Cross-Body Hammer Curl", "Biceps", "Dumbbell", "isolation"),
    ("Spider Curl", "Biceps", "Dumbbell", "isolation"),
    ("Dumbbell Preacher Curl", "Biceps", "Dumbbell", "isolation"),
    ("EZ Bar Preacher Curl", "Biceps", "EZ bar", "isolation"),
    ("Machine Curl", "Biceps", "Machine", "isolation"),
    ("Drag Curl", "Biceps", "Barbell", "isolation"),
    ("Zottman Curl", "Biceps", "Dumbbell", "isolation"),
    ("Reverse EZ Bar Curl", "Forearms", "EZ bar", "isolation"),
    ("Wrist Curl", "Forearms", "Dumbbell", "isolation"),
    ("Reverse Wrist Curl", "Forearms", "Dumbbell", "isolation"),
    ("Farmer's Carry", "Forearms", "Dumbbell", "compound"),
    ("Dead Hang", "Forearms", "Bodyweight", "core"),
    # Legs (quads)
    ("High Bar Squat", "Legs", "Barbell", "compound"),
    ("Low Bar Squat", "Legs", "Barbell", "compound"),
    ("Pause Squat", "Legs", "Barbell", "compound"),
    ("Box Squat", "Legs", "Barbell", "compound"),
    ("Smith Squat", "Legs", "Smith machine", "compound"),
    ("Belt Squat", "Legs", "Machine", "compound"),
    ("V-Squat", "Legs", "Machine", "compound"),
    ("Single-Leg Leg Press", "Legs", "Machine", "compound"),
    ("Bulgarian Split Squat", "Legs", "Dumbbell", "compound"),
    ("Smith Split Squat", "Legs", "Smith machine", "compound"),
    ("Split Squat", "Legs", "Dumbbell", "compound"),
    ("Barbell Lunge", "Legs", "Barbell", "compound"),
    ("Forward Lunge", "Legs", "Dumbbell", "compound"),
    ("Lateral Lunge", "Legs", "Dumbbell", "compound"),
    ("Sissy Squat", "Legs", "Bodyweight", "isolation"),
    ("Single-Leg Leg Extension", "Legs", "Machine", "isolation"),
    ("Spanish Squat", "Legs", "Band", "isolation"),
    ("Wall Sit", "Legs", "Bodyweight", "core"),
    # Hamstrings
    ("Single-Leg Seated Hamstring Curl", "Hamstrings", "Machine", "isolation"),
    ("Single-Leg Lying Hamstring Curl", "Hamstrings", "Machine", "isolation"),
    ("Standing Hamstring Curl", "Hamstrings", "Machine", "isolation"),
    ("Nordic Hamstring Curl", "Hamstrings", "Bodyweight", "isolation"),
    ("Stability Ball Hamstring Curl", "Hamstrings", "Bodyweight", "isolation"),
    ("Glute Ham Raise", "Hamstrings", "Bodyweight", "isolation"),
    ("Stiff-Leg Deadlift", "Hamstrings", "Barbell", "compound"),
    ("Single-Leg Romanian Deadlift", "Hamstrings", "Dumbbell", "compound"),
    ("Smith Romanian Deadlift", "Hamstrings", "Smith machine", "compound"),
    ("Sumo Deadlift", "Hamstrings", "Barbell", "compound"),
    ("Kettlebell Swing", "Hamstrings", "Kettlebell", "compound"),
    ("Cable Pull-Through", "Glutes", "Cable", "isolation"),
    # Glutes
    ("Machine Hip Thrust", "Glutes", "Machine", "compound"),
    ("Smith Hip Thrust", "Glutes", "Smith machine", "compound"),
    ("Single-Leg Hip Thrust", "Glutes", "Bodyweight", "compound"),
    ("Barbell Glute Bridge", "Glutes", "Barbell", "compound"),
    ("Cable Glute Kickback", "Glutes", "Cable", "isolation"),
    ("Glute Kickback Machine", "Glutes", "Machine", "isolation"),
    ("Hip Adduction", "Legs", "Machine", "isolation"),
    ("Copenhagen Plank", "Legs", "Bodyweight", "core"),
    # Calves
    ("Leg Press Calf Raise", "Calves", "Machine", "isolation"),
    ("Smith Calf Raise", "Calves", "Smith machine", "isolation"),
    ("Single-Leg Calf Raise", "Calves", "Dumbbell", "isolation"),
    ("Donkey Calf Raise", "Calves", "Machine", "isolation"),
    ("Tibialis Raise", "Calves", "Bodyweight", "isolation"),
    # Core
    ("Decline Sit-up", "Core", "Bodyweight", "core"),
    ("Hanging Knee Raise", "Core", "Bodyweight", "core"),
    ("Captain's Chair Leg Raise", "Core", "Machine", "core"),
    ("Machine Crunch", "Core", "Machine", "core"),
    ("Side Plank", "Core", "Bodyweight", "core"),
    ("Cable Woodchopper", "Core", "Cable", "core"),
    ("Hollow Body Hold", "Core", "Bodyweight", "core"),
    ("Bicycle Crunch", "Core", "Bodyweight", "core"),
    ("Reverse Crunch", "Core", "Bodyweight", "core"),
    ("Suitcase Carry", "Core", "Dumbbell", "core"),
    ("Bird Dog", "Core", "Bodyweight", "core"),
    ("Weighted Plank", "Core", "Plate", "core"),
    ("Landmine Rotation", "Core", "Barbell", "core"),
]

# Other names people search for (matched like words in the exercise's own name).
SEARCH_ALIASES: dict[str, str] = {
    "Seated Hamstring Curl": "seated leg curl ham",
    "Lying Hamstring Curl": "lying leg curl prone ham",
    "Standing Hamstring Curl": "standing leg curl ham",
    "Single-Leg Seated Hamstring Curl": "single leg curl ham",
    "Single-Leg Lying Hamstring Curl": "single leg curl ham",
    "Nordic Hamstring Curl": "nordic curl ham",
    "Romanian Deadlift": "rdl",
    "Dumbbell Romanian Deadlift": "db rdl",
    "Single-Leg Romanian Deadlift": "rdl",
    "Smith Romanian Deadlift": "rdl",
    "Stiff-Leg Deadlift": "sldl",
    "Leg Extension": "quad",
    "Barbell Overhead Press": "ohp military press",
    "Seated Dumbbell Shoulder Press": "db",
    "Pec Dec Fly": "pec deck butterfly",
    "Reverse Pec Dec": "rear delt pec deck",
    "Rear-Delt Fly": "rear delt reverse fly",
    "Lat Pulldown": "lat pull down",
    "Hip Abduction": "abductor",
    "Hip Adduction": "adductor",
    "Back Extension": "hyperextension hyper",
    "Curl Bar Curl": "ez bar curl",
    "EZ Bar Skull Crusher": "lying tricep extension",
    "Glute Ham Raise": "ghr",
    "Farmer's Carry": "farmers walk",
}


DEFAULT_PRESCRIPTION = {"compound": (3, "6–10"), "isolation": (3, "10–15"), "core": (2, "12–15")}

GROUP_HINTS = {
    "Forearms": ("wrist", "farmer", "dead hang"),
    "Chest": ("bench", "press", "fly", "dip", "push-up", "chest"),
    "Shoulders": ("shoulder", "lateral", "overhead", "military", "delt", "face pull", "arnold"),
    "Triceps": ("tricep", "pushdown", "skull", "extension"),
    "Back": ("row", "pulldown", "pull-up", "pull up", "chin", "lat "),
    "Biceps": ("curl",),
    "Legs": ("squat", "lunge", "leg press", "leg extension", "step-up"),
    "Hamstrings": ("deadlift", "hamstring", "rdl"),
    "Glutes": ("hip thrust", "glute", "abduction"),
    "Core": ("crunch", "twist", "plank", "leg raise", "ab "),
}


def _key(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def guess_group(name: str) -> str:
    lowered = f"{name.lower()} "
    for group, hints in GROUP_HINTS.items():
        if any(hint in lowered for hint in hints):
            return group
    return "Other"


def build_catalog(history: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge the static list with logged exercises. `history` maps lowercase name -> usage stats."""
    items: dict[str, dict[str, Any]] = {}
    for name, group, equipment, kind in EXERCISES:
        sets, reps = DEFAULT_PRESCRIPTION[kind]
        items[_key(name)] = {"name": name, "group": group, "equipment": equipment, "default_sets": sets, "default_reps": reps,
                             "times": 0, "last_date": None, "last_weight": None, "last_reps": None}
    for key, stats in history.items():
        entry = items.setdefault(key, {"name": stats["name"], "group": guess_group(stats["name"]), "equipment": "", "default_sets": 3, "default_reps": "8–12"})
        entry.update({"times": stats["times"], "last_date": stats["last_date"], "last_weight": stats["last_weight"], "last_reps": stats["last_reps"]})
    return list(items.values())


def _matches(word: str, haystack: str) -> bool:
    """A query word matches as typed, or without a plural ending ("curls" finds "curl")."""
    if word in haystack:
        return True
    for ending in ("es", "s"):
        if len(word) > len(ending) + 2 and word.endswith(ending) and word[: -len(ending)] in haystack:
            return True
    return False


def search_catalog(catalog: list[dict[str, Any]], query: str = "", group: str = "", limit: int = 40) -> list[dict[str, Any]]:
    """Every query word must appear in the name, group, or equipment; logged lifts rank first."""
    words = [word for word in _key(query).split(" ") if word]
    results = []
    for item in catalog:
        if group and item["group"] != group:
            continue
        haystack = f"{item['name']} {item['group']} {item['equipment']} {SEARCH_ALIASES.get(item['name'], '')}".lower()
        if not all(_matches(word, haystack) for word in words):
            continue
        name = item["name"].lower()
        score = (min(item.get("times", 0), 30) * 10
                 + (15 if words and name.startswith(words[0]) else 0)
                 + (8 if words and any(part.startswith(words[0]) for part in name.split()) else 0))
        results.append((-score, item["name"], item))
    results.sort(key=lambda entry: (entry[0], entry[1]))
    return [item for _, _, item in results[:limit]]


# ---------------------------------------------------------------- running

# Run workout types. `pace` is a multiplier on goal/estimated race pace per mile
# (1.0 = race pace); `structure` describes the session in plain language.
RUN_TYPES: dict[str, dict[str, Any]] = {
    "easy": {"label": "Easy run", "pace": "easy", "structure": ["Conversational effort the whole way", "Finish feeling like you could keep going"]},
    "recovery": {"label": "Recovery run", "pace": "recovery", "structure": ["Very easy — slower than easy pace", "Keep heart rate low; walk breaks are fine"]},
    "long": {"label": "Long run", "pace": "long", "structure": ["Steady, easy effort", "Practice fueling every 45 minutes on runs over 90 minutes"]},
    "strides": {"label": "Easy + strides", "pace": "easy", "structure": ["Easy run", "Finish with 6 × 20-second strides, full recovery between"]},
    "tempo": {"label": "Tempo run", "pace": "tempo", "structure": ["1 mi easy warm-up", "Middle miles at tempo — comfortably hard", "1 mi easy cool-down"]},
    "intervals": {"label": "Intervals", "pace": "interval", "structure": ["1 mi easy warm-up", "6 × 800 m at interval pace, 400 m jog between", "1 mi easy cool-down"]},
    "hills": {"label": "Hill repeats", "pace": "easy", "structure": ["1 mi easy warm-up", "8 × 60 s uphill at hard effort, jog down to recover", "Easy cool-down"]},
    "progression": {"label": "Progression run", "pace": "long", "structure": ["Start easy", "Each third a little faster", "Last third near tempo effort"]},
    "marathon_pace": {"label": "Marathon-pace run", "pace": "race", "structure": ["2 mi easy warm-up", "Middle miles at goal marathon pace", "1 mi easy cool-down"]},
    "race": {"label": "Race", "pace": "race", "structure": ["Race day — trust the training", "Start conservatively; even splits"]},
}

PACE_FACTORS = {"recovery": 1.30, "easy": 1.22, "long": 1.15, "race": 1.0, "tempo": 0.94, "interval": 0.88}
