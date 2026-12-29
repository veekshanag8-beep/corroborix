# Testing

**All incidents, logs, metrics and traces in these tests are simulated.** The live tests run real processes that really fail, but on
one computer and with small amounts of data. Nothing here measures a production system.

## Run everything

```
cd backend
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m pytest -n 4
cd ..
backend/.venv/Scripts/python -m evaluation.run --check
backend/.venv/Scripts/python -m evaluation.wording --check
cd frontend
npm run typecheck
npm test
```

On Linux and macOS use `.venv/bin/python`. CI runs all of this on every push, then starts the Docker stack, breaks it and checks the diagnosis.

| Suite | Size | Checks |
| --- | --- | --- |
| Backend | 937 tests (933 pass, 4 skipped) | Both engines, intake, security, approval, live services |
| Dashboard | 160 tests | Pages, sign-in, search, the seven investigation steps, decisions, filters, charts, independence and robustness rules |
| Labelled incidents | 82 scenarios, 246 cases | Verdict, cause, abstention, citations |
| Everyday wording | 75 sentences | Failure type, and harmless sentences left alone |

## The 18 required scenarios

`backend/tests/unit/test_scenarios.py`, one test or more each:

| Scenario | Expected |
| --- | --- |
| Normal operation | No incident |
| Sudden latency increase | Detected without a failed run |
| Gradual degradation | Detected before failure |
| Database dependency failure | The database is named, not its caller |
| Cascading failure | One origin, the rest are effects |
| Higher error rate without total failure | Detected |
| Resource spike | Detected, cause not claimed |
| Intermittent network failure | Detected as intermittent |
| Missing trace information | Reported, not guessed |
| Conflicting evidence | Lower confidence |
| Several plausible causes | Ambiguous, no change recommended |
| Too little evidence | Inconclusive |
| Duplicate signals | Counted once |
| Malformed input | Refused with a reason |
| Rejected package | Recorded, cannot be approved later |
| Package changed after approval | Approval no longer valid |
| Unauthorised approval | Refused and logged |
| Attempted execution | No such path exists |

## Read-only proof

`test_corroborix_only_ever_sends_get` runs a real incident against the demo platform and records every request that arrives.
Every one must be GET.

## False alarms

The demo platform was watched while healthy for 44 polls (about 90 seconds): 0 cases opened. This is a short run on one computer, not a false-alarm rate.

## What is not tested

- Any production system, or evidence from one
- Large volumes: the largest measured capture is about 3,000 records (about 6 seconds)
- Many simultaneous users
- The optional Claude planner against the real service (only a stand-in client)
- The live tests use real time, so a computer that stalls for a second or two can really slow a service and open its own case.
  The final version passed the full live suite 8 times in a row on one PC

## If a live test fails

`test_live_platform.py` runs the demo platform and measures real response times. On a busy computer, `test_a_database_that_slows_down_is_found_before_anything_fails` can fail because the computer itself slows the other services down. Close other programs and run that file alone. CI runs it on an otherwise idle machine.
