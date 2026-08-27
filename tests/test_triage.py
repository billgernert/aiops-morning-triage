import unittest
from datetime import datetime, timedelta, timezone

from aiops_morning_triage.triage import Finding, collect_and_triage, render


NOW = datetime(2026, 8, 27, 12, tzinfo=timezone.utc)


class Collector:
    def __init__(self, name, rows=None, fails=False):
        self.name = name
        self.rows = rows or []
        self.fails = fails

    def collect(self):
        if self.fails:
            raise RuntimeError("source failed")
        return self.rows


class Model:
    def __init__(self, fails=False):
        self.fails = fails
        self.calls = 0

    def summarize(self, findings):
        self.calls += 1
        if self.fails:
            raise RuntimeError("model failed")
        return "Check the shared dependency."


def finding(source, key="shared", severity="warning", age=timedelta(0)):
    return Finding(source, key, severity, "%s summary" % source, NOW - age)


class TriageTests(unittest.TestCase):
    def test_collector_failure_does_not_remove_other_evidence(self):
        result = collect_and_triage([Collector("bad", fails=True),
                                     Collector("good", [finding("good")])], now=NOW)
        self.assertEqual(len(result.findings), 1)
        self.assertEqual({state.source: state.status for state in result.sources}["bad"], "failed")

    def test_missing_and_stale_sources_are_explicit(self):
        result = collect_and_triage([Collector("missing"),
                                     Collector("old", [finding("old", age=timedelta(days=2))])], now=NOW)
        states = {state.source: state.status for state in result.sources}
        self.assertEqual(states, {"missing": "missing", "old": "stale"})

    def test_correlation_keeps_sources_and_highest_severity(self):
        result = collect_and_triage([Collector("one", [finding("one")]),
                                     Collector("two", [finding("two", severity="critical")])], now=NOW)
        self.assertEqual(result.findings[0].severity, "critical")
        self.assertEqual(result.findings[0].citations, ("one", "two"))

    def test_model_receives_only_correlated_hard_cases(self):
        model = Model()
        result = collect_and_triage([Collector("one", [finding("one", severity="critical")]),
                                     Collector("two", [finding("two", severity="critical")])], model, NOW)
        self.assertEqual(model.calls, 1)
        self.assertEqual(result.model_note, "Check the shared dependency.")

    def test_model_failure_falls_back_to_deterministic_report(self):
        result = collect_and_triage([Collector("one", [finding("one", severity="critical")]),
                                     Collector("two", [finding("two", severity="critical")])],
                                    Model(fails=True), NOW)
        report = render(result)
        self.assertIn("Model escalation failed", report)
        self.assertIn("sources: one, two", report)

    def test_single_source_critical_does_not_spend_model_call(self):
        model = Model()
        collect_and_triage([Collector("one", [finding("one", severity="critical")])], model, NOW)
        self.assertEqual(model.calls, 0)


if __name__ == "__main__":
    unittest.main()
