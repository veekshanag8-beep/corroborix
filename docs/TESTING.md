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
| Backend | 843 tests | Both engines, intake, security, approval, live services |
| Dashboard | 93 tests | Pages, sign-in, decisions |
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
- The live tests use real time. If the whole computer stalls for a second or two, a service really is slow, and that can open its
  own case and fail a test. In 12 repeats of the two slowdown tests with two copies running at once, one such stall failed both
  copies. The full live suite then passed 4 times in a row
