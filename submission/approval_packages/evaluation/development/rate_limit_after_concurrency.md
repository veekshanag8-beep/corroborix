# Approval package: incident-10-a09a444385, revision 1

**Package:** PKG-9A71711040C4  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.80)  
**Severity:** SEV3 (the alert is marked high; runs are failing outright)  
**Failure domain:** API failure, rate limit or dependency issue  
**Decision:** PENDING

CHG-77 changed client.concurrency on depot\_worker from 4 to 32. As a result, depot\_worker was rate limited by a service it calls. depot\_worker worked before the change and failed after it.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:07:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:00:00Z: CHG-77 changed client.concurrency on depot\_worker from 4 to 32. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:05:00Z: depot\_worker was rate limited by a service it calls: HTTP 429 too many requests from tracking API, retry after 30s (`logs/client.jsonl#1`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert extract\_incomplete was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 5 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'concurren' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-77 changed client.concurrency on depot\_worker from 4 to 32, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`changes.json#2`, `logs/client.jsonl#1` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/client.jsonl#1` and 1 more) |  (`changes.json#1`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-77 changed client.concurrency on depot\_worker from 4 to 32. (`changes.json#2`)
- depot\_worker was rate limited by a service it calls: HTTP 429 too many requests from tracking API, retry after 30s (`logs/client.jsonl#1`, `runs.json#2`)
- The alert extract\_incomplete was raised. (`alert.json#1`)

**Concluded**

- CHG-77 changed client.concurrency on depot\_worker from 4 to 32. As a result, depot\_worker was rate limited by a service it calls. depot\_worker worked before the change and failed after it. (`changes.json#2`, `logs/client.jsonl#1`, `runs.json#2` and 1 more)
- A change to 'concurren' can lead to this failure. (`changes.json#2`)
- depot\_worker worked before the change and failed after it. (`changes.json#2`, `runs.json#1`, `logs/client.jsonl#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of depot\_worker
- behaviour before the change: earlier runs, demand or limits
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set client.concurrency on depot\_worker back from 32 to 4.** (`changes.json#2`, `runs.json#1`, `logs/client.jsonl#1`)

- Setting: client.concurrency on depot\_worker
- Now: 32
- Proposed: 4
- Basis: 4 is the value recorded before CHG-77.

1. Confirm client.concurrency is still 32 on depot\_worker.
2. Change client.concurrency to 4 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: high

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.80).
- Diagnosis stability, high: Without depot-worker, a different cause would be named.
- Reversibility, low: One recorded value changes, and 32 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-77. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 32 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: depot\_worker worked before the change and failed after it.
- If not: Extraction stays incomplete or late.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm client.concurrency is 32 now.
- Confirm the failure is still happening: rate-limit responses.
- Compare request rate with the documented limit.
- Check retry behaviour for amplification.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: client.concurrency = 4. In force until CHG-77.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set client.concurrency on depot\_worker back to 32.
2. Confirm the running value is 32.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Extraction stays incomplete or late.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | was rate limited by a service it calls |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-77 changed client.concurrency on depot\_worker from 4 to 32 |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:00:00, first sign at 13:05:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `logs/client.jsonl#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.80.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | changes | A different answer would be given: depot\_worker is failing: run\_id=R2, job=depot\_worker, started\_at=2027-03-04T13:04:00Z, ended\_at=2027-03-04T13:07:00Z, status=FAILED. CHG-77 changed client.concu |
| file:changes.json | abstains | The cause could no longer be established. |
| file:runs.json | weaker | Same cause, MEDIUM to LOW. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/client.jsonl`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/client.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `runs.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e0cef7429418f0746da5f9b3600664c6f3dbd270f7082e1029b0eff2afda2ecc`
- Nothing was executed. Corroborix has no means of changing the investigated system.
