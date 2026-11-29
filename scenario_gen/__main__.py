import argparse
import json
import sys

from .generate import generate_scenarios
from .llm import OllamaBackend, MockBackend


def main():
    ap = argparse.ArgumentParser(prog="scenario_gen",
                                 description="Rail disruption scenario generator")
    ap.add_argument("request", help="business request, e.g. 'rush-hour signal failures'")
    ap.add_argument("-n", type=int, default=5, help="number of scenarios")
    ap.add_argument("--backend", choices=["ollama", "mock"], default="ollama")
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--allow-remote", action="store_true")
    ap.add_argument("--out", help="write JSON to this file (default: stdout)")
    a = ap.parse_args()
    try:
        backend = MockBackend() if a.backend == "mock" else OllamaBackend(
            a.model, a.url, a.allow_remote)
        result = generate_scenarios(a.request, a.n, backend)
    except Exception as e:  # clean CLI error, no stack trace leak
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"{result['generated']}/{result['requested']} scenarios -> {a.out} "
              f"| metrics: {result['metrics']}")
    else:
        print(text)


main()
