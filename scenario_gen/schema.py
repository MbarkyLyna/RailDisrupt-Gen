"""Scenario schema (JSON Schema for the LLM) + strict stdlib validator."""
import re

# Fictional demo network: line -> (max speed km/h, stations)
NETWORK = {
    "L1": (120, ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]),
    "L2": (100, ["Foxtrot", "Golf", "Hotel", "Charlie", "India"]),
    "L3": (140, ["Juliet", "Kilo", "Lima", "Mike", "Delta"]),
}
TYPES = ["signal_failure", "power_outage", "track_obstruction",
         "rolling_stock_breakdown", "weather", "passenger_incident",
         "infrastructure_works"]
SEVERITIES = ["minor", "moderate", "major", "critical"]
DIRECTIONS = ["both", "up", "down"]
STATIONS = sorted({s for _, sts in NETWORK.values() for s in sts})

# field -> (python type, constraints)
FIELDS = {
    "title": (str, {"min_len": 3, "max_len": 100}),
    "disruption_type": (str, {"enum": TYPES}),
    "severity": (str, {"enum": SEVERITIES}),
    "line": (str, {"enum": list(NETWORK)}),
    "station": (str, {"enum": STATIONS}),
    "direction": (str, {"enum": DIRECTIONS}),
    "start_time": (str, {"pattern": r"([01]\d|2[0-3]):[0-5]\d"}),
    "duration_min": (int, {"min": 5, "max": 720}),
    "affected_trains": (int, {"min": 0, "max": 200}),
    "expected_delay_min": (int, {"min": 0, "max": 900}),
    "speed_restriction_kmh": (int, {"min": 10, "max": 140, "nullable": True}),
    "description": (str, {"min_len": 10, "max_len": 500}),
}


def json_schema() -> dict:
    """JSON Schema sent to the LLM (structured output)."""
    props = {}
    for name, (typ, c) in FIELDS.items():
        p = {"type": "integer" if typ is int else "string"}
        if "enum" in c:
            p["enum"] = c["enum"]
        if "pattern" in c:
            p["pattern"] = "^" + c["pattern"] + "$"
        if "min_len" in c:
            p["minLength"], p["maxLength"] = c["min_len"], c["max_len"]
        if "min" in c:
            p["minimum"], p["maximum"] = c["min"], c["max"]
        if c.get("nullable"):
            p["type"] = [p["type"], "null"]
        props[name] = p
    return {"type": "object", "properties": props,
            "required": list(FIELDS), "additionalProperties": False}


def validate_schema(obj) -> list:
    """Return a list of schema errors (empty = valid). Never raises."""
    if not isinstance(obj, dict):
        return ["scenario must be a JSON object"]
    errs = [f"unknown field: {k}" for k in obj if k not in FIELDS]
    for name, (typ, c) in FIELDS.items():
        if name not in obj:
            errs.append(f"missing field: {name}")
            continue
        v = obj[name]
        if v is None and c.get("nullable"):
            continue
        if typ is int and (not isinstance(v, int) or isinstance(v, bool)):
            errs.append(f"{name}: must be an integer")
            continue
        if typ is str and not isinstance(v, str):
            errs.append(f"{name}: must be a string")
            continue
        if "enum" in c and v not in c["enum"]:
            errs.append(f"{name}: must be one of {c['enum']}")
        if "pattern" in c and not re.fullmatch(c["pattern"], v):
            errs.append(f"{name}: invalid format")
        if "min_len" in c and not c["min_len"] <= len(v) <= c["max_len"]:
            errs.append(f"{name}: length must be {c['min_len']}-{c['max_len']}")
        if "min" in c and not c["min"] <= v <= c["max"]:
            errs.append(f"{name}: must be between {c['min']} and {c['max']}")
    return errs
