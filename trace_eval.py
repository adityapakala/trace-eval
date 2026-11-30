"""Score diagnostic answers against labeled synthetic trace cases."""

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Case:
    name: str
    family: str
    cause: str
    evidence: frozenset[str]
    events: tuple[tuple[str, str, str], ...]


# Each event is (service, status, evidence ID). Events are ordered by time.
CASES = (
    Case("cache-timeout", "dependency", "cache", frozenset({"c2"}),
         (("api", "ok", "c1"), ("cache", "timeout", "c2"), ("api", "error", "c3"))),
    Case("queue-saturation", "dependency", "queue", frozenset({"q1"}),
         (("queue", "saturated", "q1"), ("worker", "timeout", "q2"))),
    Case("invalid-schema", "configuration", "validator", frozenset({"v2"}),
         (("gateway", "ok", "v1"), ("validator", "invalid", "v2"), ("api", "error", "v3"))),
    Case("api-overload", "capacity", "api", frozenset({"a1"}),
         (("api", "saturated", "a1"), ("api", "error", "a2"))),
    Case("healthy-request", "healthy", "unknown", frozenset(),
         (("api", "ok", "h1"), ("cache", "ok", "h2"))),
    Case("partial-trace", "ambiguous", "unknown", frozenset(),
         (("api", "error", "p1"),)),
    Case("parallel-errors", "ambiguous", "unknown", frozenset(),
         (("cache", "timeout", "x1"), ("queue", "saturated", "x2"))),
    Case("intermittent-timeout", "dependency", "cache", frozenset({"i1", "i2"}),
         (("cache", "timeout", "i1"), ("cache", "timeout", "i2"), ("api", "error", "i3"))),
)


def last_failure(case):
    for service, status, event_id in reversed(case.events):
        if status != "ok":
            return service, [event_id]
    return "unknown", []


def specific_signal(case):
    signals = [(service, event_id) for service, status, event_id in case.events
               if status in {"timeout", "invalid", "saturated"}]
    services = {service for service, _ in signals}
    if len(services) == 1:
        return services.pop(), [event_id for _, event_id in signals]
    return "unknown", []


def score(cases, predictions):
    expected = {case.name for case in cases}
    if set(predictions) != expected:
        raise ValueError("Predictions must contain exactly the benchmark case IDs")
    counts = defaultdict(lambda: {"total": 0, "cause_correct": 0, "evidence_exact": 0,
                                 "joint_pass": 0, "false_assertions": 0})
    failures = []
    for case in cases:
        prediction = predictions[case.name]
        cause, evidence = prediction["cause"], prediction["evidence"]
        if not isinstance(cause, str) or not isinstance(evidence, list) or not all(
            isinstance(event_id, str) for event_id in evidence
        ):
            raise ValueError(f"{case.name}: expected a string cause and a list of evidence IDs")
        citations = set(evidence)
        cause_correct = cause == case.cause
        evidence_exact = citations == case.evidence
        false_assertion = case.cause == "unknown" and cause != "unknown"
        for bucket in (counts["overall"], counts[case.family]):
            bucket["total"] += 1
            bucket["cause_correct"] += cause_correct
            bucket["evidence_exact"] += evidence_exact
            bucket["joint_pass"] += cause_correct and evidence_exact
            bucket["false_assertions"] += false_assertion
        if not (cause_correct and evidence_exact):
            failures.append({"case": case.name, "expected_cause": case.cause, "cause": cause,
                             "missing_evidence": sorted(case.evidence - citations),
                             "extra_evidence": sorted(citations - case.evidence)})
    return {"counts": dict(counts), "failures": failures}


def predict(solver):
    return {case.name: {"cause": cause, "evidence": evidence}
            for case in CASES for cause, evidence in [solver(case)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, help="Score a JSON object keyed by case ID")
    parser.add_argument("--write-cases", type=Path, help="Export case IDs and trace events")
    args = parser.parse_args()
    if args.write_cases:
        args.write_cases.write_text(json.dumps({case.name: case.events for case in CASES}, indent=2) + "\n")
    if args.predictions:
        report = score(CASES, json.loads(args.predictions.read_text()))
    else:
        report = {solver.__name__: score(CASES, predict(solver))
                  for solver in (last_failure, specific_signal)}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
