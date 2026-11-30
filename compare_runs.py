"""Compare two prediction files and report per-case evaluation regressions."""

import argparse
import json
from pathlib import Path

from trace_eval import CASES, score


def compare(baseline, candidate):
    before = score(CASES, baseline)
    after = score(CASES, candidate)
    before_failed = {row["case"] for row in before["failures"]}
    after_failed = {row["case"] for row in after["failures"]}
    return {
        "baseline": before["counts"]["overall"],
        "candidate": after["counts"]["overall"],
        "regressions": sorted(after_failed - before_failed),
        "improvements": sorted(before_failed - after_failed),
        "candidate_failures": after["failures"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--fail-on-regression", action="store_true")
    args = parser.parse_args()
    try:
        report = compare(json.loads(args.baseline.read_text()), json.loads(args.candidate.read_text()))
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return int(args.fail_on_regression and bool(report["regressions"]))


if __name__ == "__main__":
    raise SystemExit(main())
