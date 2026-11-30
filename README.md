# Trace Eval

**An offline benchmark for root-cause diagnosis and evidence citation.**

A downstream error often appears after the event that explains it. This benchmark scores whether a diagnostic system identifies the labeled cause, cites the exact supporting events, and abstains when the evidence is inconclusive.

## Run the benchmark

Python 3.10+ and the standard library are sufficient.

```sh
python trace_eval.py
python trace_eval.py --write-cases cases.json
python trace_eval.py --predictions predictions.json
```

The export maps case IDs to ordered `[service, status, event_id]` entries. Make a prediction for every case ID. Each prediction has the shape `{"cause":"cache","evidence":["c2"]}`. Use `"unknown"` and an empty evidence list to abstain. The scorer reports overall and per-category counts, plus missing and extra evidence for failed cases.

## Reference run

| Baseline | Correct cause | Exact evidence | Both correct | False assertions |
| --- | ---: | ---: | ---: | ---: |
| Last non-OK event | 2/8 | 1/8 | 1/8 | 2/3 |
| Unique service with a specific failure signal | 7/8 | 7/8 | 7/8 | 0/3 |

The more selective baseline still abstains on queue saturation because both the queue and worker emit specific failure signals. A dependency graph or richer timing data could help resolve that case. The eight synthetic cases illustrate scoring behavior. The reported numbers characterize these fixtures and do not estimate production performance.

## Compare two runs

Use the comparator to see which cases improved or regressed, even when the overall score stays flat. A case counts as passing when both its cause and evidence match the benchmark labels.

Generate two example prediction files from the included heuristics:

```sh
python -c 'import json; from trace_eval import predict, last_failure; print(json.dumps(predict(last_failure)))' > baseline.json
python -c 'import json; from trace_eval import predict, specific_signal; print(json.dumps(predict(specific_signal)))' > candidate.json
python compare_runs.py baseline.json candidate.json --fail-on-regression
```

This example reports six improved cases and zero regressions. Swap the files to see the gate exit with status 1. Omit the flag to generate a report without gating the run.
