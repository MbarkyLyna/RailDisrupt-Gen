# RailDisrupt-Gen

**LLM-powered rail disruption scenario generator with schema validation, rule-based checks and diversity metrics.**

RailDisrupt-Gen turns a plain-language business request (e.g. *"rush-hour signal failures on L1"*) into
**structured, validated disruption scenarios** that can feed a rail traffic simulation to test network robustness.
It runs on a **local open-source LLM** (via [Ollama](https://ollama.com)) and has **zero Python dependencies**.

---

## Table of contents
1. [Why this project](#why-this-project)
2. [How it works](#how-it-works)
3. [Quick start](#quick-start)
4. [Usage](#usage)
5. [Scenario schema](#scenario-schema)
6. [Business rules](#business-rules)
7. [Evaluation metrics](#evaluation-metrics)
8. [Measured results](#measured-results)
9. [Example output](#example-output)
10. [Project structure](#project-structure)
11. [Tests](#tests)
12. [Security](#security)
13. [Limitations](#limitations)
14. [Roadmap](#roadmap)
15. [License](#license)

---

## Why this project
Testing a rail system's robustness requires many **realistic, varied and coherent** disruption scenarios.
Writing them by hand is slow, and raw LLM output is unreliable (wrong fields, impossible values, repetitive ideas).
This project shows a minimal, trustworthy pipeline:

- the LLM **proposes** scenarios,
- a strict schema and domain rules **verify** them,
- invalid outputs are **repaired** through error feedback,
- the final set is **measured** for diversity and coverage.

## How it works

```
 business request
        |
        v
 +----------------+    JSON Schema     +--------------------+
 |  LLM (Ollama)  | -----------------> |  Schema validator  |--- invalid --+
 +----------------+  (constrained)     +--------------------+              |
        ^                                         | valid                  |
        |                                         v                        |
        |                              +--------------------+              |
        |                              |  Business rules    |--- invalid --+
        |                              +--------------------+              |
        |                                         | valid                  |
        |   errors sent back (max 3 attempts)     v                        |
        +-----------------------------------  accepted scenario  <---------+
                                                  |
                                                  v
                                   diversity + coverage metrics -> JSON output
```

Each new scenario is generated knowing the previous ones, so the model is asked to be clearly different.

## Quick start

**Requirements:** Python 3.9+ and [Ollama](https://ollama.com) (only for the LLM backend).

```bash
git clone https://github.com/MbarkyLyna/RailDisrupt-Gen.git
cd RailDisrupt-Gen

# Pull a small open-source model (about 2 GB)
ollama pull qwen2.5:3b

# Generate 5 scenarios
python -m scenario_gen "rush-hour signal failures on L1" -n 5 --out scenarios.json
```

No LLM available? Try the offline demo (deterministic mock generator):

```bash
python -m scenario_gen "rush-hour disruptions" -n 8 --backend mock
```

## Usage

```
python -m scenario_gen REQUEST [-n N] [--backend {ollama,mock}] [--model MODEL]
                               [--url URL] [--allow-remote] [--out FILE]
```

| Option | Default | Description |
|---|---|---|
| `REQUEST` | required | Business request, 1-500 characters |
| `-n` | `5` | Number of scenarios (1-50) |
| `--backend` | `ollama` | `ollama` (local LLM) or `mock` (offline, deterministic) |
| `--model` | `qwen2.5:3b` | Any Ollama model that supports structured output |
| `--url` | `http://localhost:11434` | Ollama server URL |
| `--allow-remote` | off | Allow a non-local Ollama host |
| `--out` | stdout | Write the JSON result to a file |

Python usage:

```python
from scenario_gen.generate import generate_scenarios
from scenario_gen.llm import OllamaBackend

result = generate_scenarios("storm disruptions on L3", 5, OllamaBackend("qwen2.5:3b"))
print(result["metrics"])
```

## Scenario schema

Every scenario must contain exactly these fields (unknown fields are rejected):

| Field | Type | Constraint |
|---|---|---|
| `title` | string | 3-100 characters |
| `disruption_type` | enum | `signal_failure`, `power_outage`, `track_obstruction`, `rolling_stock_breakdown`, `weather`, `passenger_incident`, `infrastructure_works` |
| `severity` | enum | `minor`, `moderate`, `major`, `critical` |
| `line` | enum | `L1`, `L2`, `L3` (demo network) |
| `station` | enum | Any station of the demo network |
| `direction` | enum | `both`, `up`, `down` |
| `start_time` | string | `HH:MM`, 24-hour |
| `duration_min` | integer | 5-720 |
| `affected_trains` | integer | 0-200 |
| `expected_delay_min` | integer | 0-900 |
| `speed_restriction_kmh` | integer or null | 10-140 |
| `description` | string | 10-500 characters |

The same schema is sent to the LLM as a JSON Schema (structured output) and re-checked locally by a strict validator,
so the output is never trusted blindly.

## Business rules

Applied after the schema check (`scenario_gen/rules.py`):

| Rule | Purpose |
|---|---|
| Station must belong to the chosen line | Network consistency |
| Duration > 240 min requires `major` or `critical` | Severity coherence |
| Duration > 90 min cannot be `minor` | Severity coherence |
| Duration <= 15 min cannot be `critical` | Severity coherence |
| Delay <= duration + 60 min | Plausible impact |
| Non-minor disruptions must have a delay > 0 | Plausible impact |
| `weather` and `infrastructure_works` require a speed restriction | Operational realism |
| Speed restriction must be below the line's maximum speed | Operational realism |
| `power_outage` has no speed restriction | Trains are stopped |
| `power_outage` and `track_obstruction` affect at least 1 train | Blocking events |

## Evaluation metrics

- **Validity:** every returned scenario passed both the schema and the rules. `rejected_attempts` reports how many LLM outputs were refused along the way.
- **Diversity (0-1):** mean pairwise distance between scenarios. Each pair is compared on categorical fields (type, severity, line, station, direction), duration, start time (circular, 24 h) and description word overlap (Jaccard), with equal weights. 0 means identical, 1 means maximally different.
- **Coverage (0-1):** share of the `disruption_type x severity` grid (7 x 4 = 28 cells) covered by the set.

## Measured results

One real run on a local 3B model, on a narrow request:

```bash
python -m scenario_gen "rush-hour signal failures on L1" -n 20 --out examples/llm_run.json
```

| Item | Value |
|---|---|
| Model | `qwen2.5:3b` via Ollama (local, CPU) |
| Request | "rush-hour signal failures on L1" |
| Scenarios generated | **20 / 20**, all passing schema and rule checks |
| Rejected LLM attempts | **8** (20 accepted + 8 rejected = 28 attempts, **71%** attempt-level validity) |
| Line match (L1) | **100%** (20 / 20) |
| Disruption type match (signal failure) | **85%** (17 / 20); the other 3 were 2 rolling stock breakdowns and 1 power outage |
| Diversity | **0.362** |
| Coverage | **0.214** (6 of 28 type x severity cells) |

How to read it:
- About 3 in 10 raw LLM outputs broke the schema or a business rule and were rejected; the validation loop repaired them, so the final set is valid by construction.
- Validity is measured per attempt, not per scenario, because one scenario can consume several attempts.
- Coverage is capped by the request: "signal failures" can reach at most 4 cells (one per severity). Reaching 6 reflects the 3 off-type scenarios.
- This is a single run (n=20). Results vary between runs and models.

## Example output

```json
{
  "request": "rush-hour disruptions on the network",
  "requested": 8,
  "generated": 8,
  "rejected_attempts": 0,
  "metrics": { "diversity": 0.453, "coverage": 0.286 },
  "scenarios": [
    {
      "id": "SC-001",
      "title": "Infrastructure Works on L2",
      "disruption_type": "infrastructure_works",
      "severity": "critical",
      "line": "L2",
      "station": "Charlie",
      "direction": "up",
      "start_time": "15:30",
      "duration_min": 308,
      "affected_trains": 38,
      "expected_delay_min": 112,
      "speed_restriction_kmh": 62,
      "description": "Simulated infrastructure works (critical) affecting L2; request: rush-hour disruptions on the network"
    }
  ]
}
```

The example above and [`examples/sample_output.json`](examples/sample_output.json) come from the offline **mock** backend (its numbers are not LLM results).
Real LLM output from the run above is in `examples/llm_run.json` (if you commit it).

## Project structure

```
RailDisrupt-Gen/
├── scenario_gen/
│   ├── __main__.py     # command-line interface
│   ├── schema.py       # scenario schema, JSON Schema for the LLM, validator, demo network
│   ├── rules.py        # rule-based validity checks
│   ├── diversity.py    # diversity and coverage metrics
│   ├── llm.py          # Ollama backend + deterministic mock backend
│   └── generate.py     # generate -> validate -> retry loop
├── tests/test_all.py   # unit tests (standard library unittest)
├── examples/sample_output.json
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

Covers schema errors, every rule family, diversity and coverage, the retry loop on bad LLM output,
input limits and the remote-host refusal.

## Security

- **No third-party dependencies:** nothing to patch or audit beyond the Python standard library.
- **No dynamic code execution:** no `eval`, `exec`, `pickle` or shell calls. LLM output is parsed only with `json` and fully validated.
- **Closed schema:** unknown fields, wrong types and out-of-range values are rejected.
- **Network restrictions:** the Ollama URL must be `http(s)`, and non-local hosts are refused unless `--allow-remote` is set.
- **Resource limits:** request length (500 characters), scenario count (50), LLM response size (1 MB), request timeout (120 s) and retries (3).
- **Clean errors:** the CLI prints a short message instead of stack traces.

Note: `--allow-remote` sends your requests to the host you choose over plain HTTP unless you use an `https://` URL.

## Limitations

- The network (3 lines, 13 stations) is fictional; replace `NETWORK` in `schema.py` with real topology.
- Rules are illustrative, not operational railway rules.
- Small models need several attempts: in the measured run, 8 of 28 raw outputs (29%) were rejected.
- Nothing yet checks that scenarios match the request: 3 of 20 had a different disruption type than requested, which also slightly inflates diversity.
- The diversity metric is a heuristic, not a guarantee of realism.
- Scenarios are generated and checked, but not yet executed in a traffic simulator.

## Roadmap

- Feed scenarios into a rail traffic simulator and measure KPI impact (delay, cancelled trains, recovery time).
- Load the network and rules from configuration files.
- Add a request-match check (type and line named in the request) that retries off-type scenarios.
- Log per-scenario attempts to report a first-try pass rate.
- Add multi-event (cascading) scenarios.
- Add a diversity-driven selection step (keep the most different subset).

## License

MIT, see [LICENSE](LICENSE).