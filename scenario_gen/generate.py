"""Generation loop: LLM -> schema check -> rule check -> retry -> metrics."""
from .schema import validate_schema
from .rules import check_rules
from .diversity import diversity_score, coverage

MAX_REQUEST_LEN = 500
MAX_SCENARIOS = 50
RETRIES = 3


def validate(s) -> list:
    errs = validate_schema(s)
    return errs or check_rules(s)


def generate_scenarios(request: str, n: int, backend) -> dict:
    request = (request or "").strip()
    if not request or len(request) > MAX_REQUEST_LEN:
        raise ValueError(f"request must be 1-{MAX_REQUEST_LEN} characters")
    if not 1 <= n <= MAX_SCENARIOS:
        raise ValueError(f"n must be between 1 and {MAX_SCENARIOS}")
    accepted, rejected = [], 0
    for i in range(n):
        feedback = []
        for _ in range(RETRIES):
            try:
                cand = backend.generate(request, accepted, feedback)
            except (ValueError, KeyError, TypeError) as e:
                feedback = [f"invalid JSON output ({type(e).__name__})"]
                rejected += 1
                continue
            errs = validate(cand)
            if not errs:
                accepted.append({"id": f"SC-{i + 1:03d}", **cand})
                break
            rejected += 1
            feedback = errs
    return {
        "request": request,
        "requested": n,
        "generated": len(accepted),
        "rejected_attempts": rejected,
        "metrics": {"diversity": diversity_score(accepted),
                    "coverage": coverage(accepted)},
        "scenarios": accepted,
    }
