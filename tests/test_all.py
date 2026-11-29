import copy
import unittest

from scenario_gen.schema import validate_schema, json_schema
from scenario_gen.rules import check_rules
from scenario_gen.diversity import diversity_score, coverage
from scenario_gen.generate import generate_scenarios, validate
from scenario_gen.llm import MockBackend, OllamaBackend

GOOD = {
    "title": "Signal failure on L1", "disruption_type": "signal_failure",
    "severity": "moderate", "line": "L1", "station": "Bravo",
    "direction": "both", "start_time": "08:15", "duration_min": 60,
    "affected_trains": 12, "expected_delay_min": 25,
    "speed_restriction_kmh": None,
    "description": "Signal failure near Bravo during morning peak.",
}


def variant(**kw):
    d = copy.deepcopy(GOOD)
    d.update(kw)
    return d


class Tests(unittest.TestCase):
    def test_good_is_valid(self):
        self.assertEqual(validate(GOOD), [])

    def test_schema_errors(self):
        self.assertTrue(validate_schema(variant(duration_min="60")))
        self.assertTrue(validate_schema(variant(start_time="25:99")))
        self.assertTrue(validate_schema(variant(line="L9")))
        self.assertTrue(validate_schema(variant(duration_min=True)))
        self.assertTrue(validate_schema({**GOOD, "extra": 1}))
        self.assertTrue(validate_schema([1]))
        self.assertTrue(validate_schema({}))

    def test_rules(self):
        self.assertTrue(check_rules(variant(station="Foxtrot")))
        self.assertTrue(check_rules(variant(severity="minor", duration_min=200)))
        self.assertTrue(check_rules(variant(disruption_type="weather")))
        self.assertTrue(check_rules(variant(disruption_type="power_outage",
                                            speed_restriction_kmh=50)))
        self.assertTrue(check_rules(variant(expected_delay_min=500)))

    def test_diversity(self):
        self.assertEqual(diversity_score([GOOD, GOOD]), 0.0)
        other = variant(line="L3", station="Kilo", disruption_type="weather",
                        speed_restriction_kmh=60, start_time="20:00",
                        duration_min=300, severity="major",
                        description="Heavy storm wind gusts closing viaduct.")
        self.assertGreater(diversity_score([GOOD, other]), 0.4)
        self.assertGreater(coverage([GOOD, other]), 0)

    def test_pipeline_mock(self):
        r = generate_scenarios("rush hour disruptions", 8, MockBackend(1))
        self.assertEqual(r["generated"], 8)
        for s in r["scenarios"]:
            self.assertEqual(validate({k: v for k, v in s.items() if k != "id"}), [])
        self.assertGreater(r["metrics"]["diversity"], 0.2)

    def test_input_limits(self):
        for bad in [("", 1), ("x" * 501, 1), ("ok", 0), ("ok", 51)]:
            with self.assertRaises(ValueError):
                generate_scenarios(*bad, MockBackend())

    def test_bad_llm_output_retried(self):
        class Flaky:
            calls = 0
            def generate(self, *_):
                Flaky.calls += 1
                return {"bogus": 1} if Flaky.calls == 1 else GOOD
        r = generate_scenarios("x", 1, Flaky())
        self.assertEqual(r["generated"], 1)
        self.assertEqual(r["rejected_attempts"], 1)

    def test_remote_refused(self):
        with self.assertRaises(ValueError):
            OllamaBackend(url="http://example.com:11434")
        with self.assertRaises(ValueError):
            OllamaBackend(url="file:///etc/passwd", allow_remote=True)
        OllamaBackend(url="http://localhost:11434")

    def test_json_schema(self):
        self.assertFalse(json_schema()["additionalProperties"])


if __name__ == "__main__":
    unittest.main()
