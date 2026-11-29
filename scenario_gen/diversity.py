"""Diversity and coverage metrics for a set of scenarios."""
from itertools import combinations
from .schema import TYPES, SEVERITIES

CATEGORICAL = ["disruption_type", "severity", "line", "station", "direction"]


def _minutes(t):
    return int(t[:2]) * 60 + int(t[3:])


def _tokens(s):
    return {w for w in s["description"].lower().split() if len(w) > 3}


def distance(a: dict, b: dict) -> float:
    """Distance in [0,1] between two scenarios (equal-weight components)."""
    cat = sum(a[k] != b[k] for k in CATEGORICAL) / len(CATEGORICAL)
    dur = abs(a["duration_min"] - b["duration_min"]) / 715
    t = abs(_minutes(a["start_time"]) - _minutes(b["start_time"]))
    time = min(t, 1440 - t) / 720
    ta, tb = _tokens(a), _tokens(b)
    text = 1 - (len(ta & tb) / len(ta | tb) if ta | tb else 1)
    return (cat + dur + time + text) / 4


def diversity_score(scenarios: list) -> float:
    """Mean pairwise distance (0 = identical, 1 = maximally different)."""
    if len(scenarios) < 2:
        return 0.0
    ds = [distance(a, b) for a, b in combinations(scenarios, 2)]
    return round(sum(ds) / len(ds), 3)


def coverage(scenarios: list) -> float:
    """Share of (disruption_type x severity) cells covered."""
    seen = {(s["disruption_type"], s["severity"]) for s in scenarios}
    return round(len(seen) / (len(TYPES) * len(SEVERITIES)), 3)
