"""Rule-based business validity checks (domain coherence)."""
from .schema import NETWORK

NEEDS_SPEED_LIMIT = {"weather", "infrastructure_works"}


def check_rules(s: dict) -> list:
    """Return a list of rule violations for a schema-valid scenario."""
    errs = []
    max_speed, stations = NETWORK[s["line"]]
    if s["station"] not in stations:
        errs.append(f"station {s['station']} is not on line {s['line']}")
    d, sev = s["duration_min"], s["severity"]
    if d > 240 and sev in ("minor", "moderate"):
        errs.append("duration > 240 min requires severity major/critical")
    elif d > 90 and sev == "minor":
        errs.append("duration > 90 min cannot be minor")
    if d <= 15 and sev == "critical":
        errs.append("duration <= 15 min cannot be critical")
    if s["expected_delay_min"] > d + 60:
        errs.append("expected_delay_min implausibly larger than duration + 60")
    if sev != "minor" and s["expected_delay_min"] == 0:
        errs.append("non-minor disruption must have a delay > 0")
    sp = s["speed_restriction_kmh"]
    if s["disruption_type"] in NEEDS_SPEED_LIMIT and sp is None:
        errs.append(f"{s['disruption_type']} requires speed_restriction_kmh")
    if sp is not None and sp >= max_speed:
        errs.append(f"speed restriction must be below line max ({max_speed})")
    if s["disruption_type"] == "power_outage" and sp is not None:
        errs.append("power_outage stops trains: no speed restriction")
    if s["disruption_type"] in ("power_outage", "track_obstruction") \
            and s["affected_trains"] == 0:
        errs.append("blocking disruption must affect at least 1 train")
    return errs
