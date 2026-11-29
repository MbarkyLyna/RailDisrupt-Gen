"""Backends: Ollama (local open-source LLM) and a deterministic mock."""
import json
import random
import urllib.error
import urllib.parse
import urllib.request

from .schema import NETWORK, TYPES, SEVERITIES, DIRECTIONS, json_schema

MAX_RESPONSE_BYTES = 1_000_000
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

SYSTEM = (
    "You generate rail traffic disruption scenarios for a simulation. "
    "Reply ONLY with one JSON object matching the schema. "
    f"Network (line: stations): { {k: v[1] for k, v in NETWORK.items()} }. "
    f"Max speeds km/h: { {k: v[0] for k, v in NETWORK.items()} }. "
    "Rules: station must be on the line; longer disruptions need higher "
    "severity; weather/infrastructure_works need a speed restriction below "
    "line max; power_outage has no speed restriction; "
    "use null for speed_restriction_kmh when not applicable. "
    "Formats: start_time is HH:MM (24h); duration_min 5-720; "
    "affected_trains 0-200; expected_delay_min 0-900; "
    "speed_restriction_kmh 10-140 or null; title 3-100 chars; "
    "description 10-500 chars."
)


def _check_url(url: str, allow_remote: bool) -> str:
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("invalid Ollama URL")
    if p.hostname not in LOCAL_HOSTS and not allow_remote:
        raise ValueError("remote Ollama host refused (use --allow-remote)")
    return url.rstrip("/")


class OllamaBackend:
    def __init__(self, model="qwen2.5:3b", url="http://localhost:11434",
                 allow_remote=False, timeout=120):
        self.model, self.timeout = model, timeout
        self.url = _check_url(url, allow_remote)

    def generate(self, request: str, previous: list, feedback: list) -> dict:
        prompt = f"Request: {request}\n"
        if previous:
            brief = [f"{p['disruption_type']}/{p['line']}/{p['station']}/"
                     f"{p['severity']}" for p in previous]
            prompt += f"Already generated (be clearly different): {brief}\n"
        if feedback:
            prompt += f"Fix these problems from your last attempt: {feedback}\n"
        body = json.dumps({
            "model": self.model, "system": SYSTEM, "prompt": prompt,
            "format": json_schema(), "stream": False,
            "options": {"temperature": 0.9},
        }).encode()
        req = urllib.request.Request(
            self.url + "/api/generate", data=body,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:  # nosec B310
                raw = r.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as e:
            detail = e.read(300).decode("utf-8", "replace")
            raise RuntimeError(f"Ollama HTTP {e.code}: {detail}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"cannot reach Ollama: {e.reason}") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("LLM response too large")
        return json.loads(json.loads(raw)["response"])


class MockBackend:
    """Deterministic offline generator, useful for demos and tests."""

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def generate(self, request, previous, feedback):
        r = self.rng
        line = r.choice(list(NETWORK))
        max_speed, stations = NETWORK[line]
        typ = r.choice(TYPES)
        sev = r.choice(SEVERITIES)
        dur = {"minor": r.randint(5, 30), "moderate": r.randint(30, 90),
               "major": r.randint(90, 240), "critical": r.randint(60, 480)}[sev]
        limited = typ in ("weather", "infrastructure_works")
        return {
            "title": f"{typ.replace('_', ' ').title()} on {line}",
            "disruption_type": typ, "severity": sev, "line": line,
            "station": r.choice(stations), "direction": r.choice(DIRECTIONS),
            "start_time": f"{r.randint(0, 23):02d}:{r.choice([0, 15, 30, 45]):02d}",
            "duration_min": dur,
            "affected_trains": r.randint(1, 40),
            "expected_delay_min": r.randint(1, dur),
            "speed_restriction_kmh": r.randint(30, max_speed - 20)
            if limited else None,
            "description": f"Simulated {typ.replace('_', ' ')} ({sev}) "
                           f"affecting {line}; request: {request[:80]}",
        }