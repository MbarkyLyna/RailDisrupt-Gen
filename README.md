# Rail Disruption Scenario Generator

A small tool that turns a business request (e.g. *"rush-hour signal failures on L1"*) into
**validated disruption scenarios** for a rail simulation, using a local open-source LLM.

```
request -> LLM (JSON-schema constrained) -> schema validation -> rule-based checks
        -> retry with error feedback -> diversity + coverage metrics -> JSON
```

## Features
- **Strict schema**: 12 typed fields, enums, ranges, no unknown fields (hand-written validator).
- **Rule-based validity checks**: station belongs to the line, severity consistent with duration,
  plausible delays, speed restrictions below line max, weather/works require a speed limit, etc.
- **Self-repair loop**: invalid output is sent back to the LLM with the exact errors (3 attempts).
- **Diversity score** (mean pairwise distance, 0-1) and **coverage** (disruption type x severity grid).
- **Zero Python dependencies** (standard library only). LLM runs locally via [Ollama](https://ollama.com) (free, open source).

## Quick start
```bash
# 1. Install Ollama and pull a small model
ollama pull qwen2.5:3b

# 2. Generate scenarios (Python 3.9+)
python -m scenario_gen "rush-hour signal failures on L1" -n 5 --out scenarios.json

# Offline demo without any LLM
python -m scenario_gen "rush-hour disruptions" -n 8 --backend mock
```

Options: `--model`, `--url` (default `http://localhost:11434`), `-n` (1-50), `--out`.

## Output example
See `examples/sample_output.json` (generated with the mock backend).
```json
{
  "generated": 8,
  "metrics": {"diversity": 0.453, "coverage": 0.286},
  "scenarios": [{"id": "SC-001", "disruption_type": "weather", "severity": "major", "line": "L2", "...": "..."}]
}
```

## Tests
```bash
python -m unittest discover -s tests -v
```

## Project layout
| File | Role |
|---|---|
| `scenario_gen/schema.py` | Scenario schema, JSON Schema for the LLM, validator |
| `scenario_gen/rules.py` | Business rules on a demo network |
| `scenario_gen/diversity.py` | Diversity and coverage metrics |
| `scenario_gen/llm.py` | Ollama backend + deterministic mock |
| `scenario_gen/generate.py` | Generate -> validate -> retry loop |

## Security notes
- No third-party dependencies, so no dependency vulnerabilities to track.
- No `eval`/`exec`/`pickle`/shell calls; LLM output is parsed only with `json` and fully validated.
- Ollama URL restricted to `http(s)` on localhost unless `--allow-remote` is passed.
- Request length (500 chars), scenario count (50), response size (1 MB) and timeouts are capped.
- The LLM can never emit fields or values outside the schema: anything else is rejected.

## Limitations (honest scope)
- Demo network is fictional and small; replace `NETWORK` in `schema.py` with real topology.
- Rules are illustrative, not operational railway rules.
- Small models may need several retries; rejected attempts are reported in the output.

## Extending
Add rules in `rules.py`, new fields in `schema.py`, or plug the JSON into a simulator
and compute KPI impact (delay, cancelled trains) per scenario.

## License
MIT
