# Approval package: incident-13-ddef928962, revision 1

**Package:** PKG-0122C0B9E1C2  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** API failure, rate limit or dependency issue  
**Decision:** PENDING

CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400. As a result, depot\_worker was rate limited by a service it calls. 80 requests per minute fit the stated limit of 100. 400 do not.

## Causal chain

1. **Trigger.** 2027-03-04T13:03:00Z: CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:03:00Z: 80 requests per minute fit the stated limit of 100. 400 do not. (`changes.json#1`, `client.log#2`)
3. **Mechanism.** 2027-03-04T13:07:00Z: depot\_worker was rate limited by a service it calls: depot\_worker: giving up after 5 retries: HTTP 429 Too Many Requests (`client.log#2`, `client.log#3`)
4. **Symptom.** 2027-03-04T13:11:00Z: The alert pull\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'request' can lead to this failure. |
| counterfactual | PASS | 80 requests per minute fit the stated limit of 100. 400 do not. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400, and this caused it. | selected | 80 requests per minute fit the stated limit of 100. 400 do not. |  (`changes.json#1`, `client.log#2`) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `client.log#2` and 1 more) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400. (`changes.json#1`)
- depot\_worker was rate limited by a service it calls: depot\_worker: giving up after 5 retries: HTTP 429 Too Many Requests (`client.log#2`, `client.log#3`)
- The alert pull\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400. As a result, depot\_worker was rate limited by a service it calls. 80 requests per minute fit the stated limit of 100. 400 do not. (`changes.json#1`, `client.log#2`, `client.log#3` and 1 more)
- A change to 'request' can lead to this failure. (`changes.json#1`)
- 80 requests per minute fit the stated limit of 100. 400 do not. (`changes.json#1`, `client.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set client.requests\_per\_minute on depot\_worker back from 400 to 80.** (`changes.json#1`, `client.log#2`)

- Setting: client.requests\_per\_minute on depot\_worker
- Now: 400
- Proposed: 80
- Basis: 80 is the value recorded before CHG-300.

1. Confirm client.requests\_per\_minute is still 400 on depot\_worker.
2. Change client.requests\_per\_minute to 80 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 400 can be put back. (`changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-300. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 400 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 2 failure record(s). (`client.log#2`, `client.log#3`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: 80 requests per minute fit the stated limit of 100. 400 do not.
- If not: Extraction stays incomplete or late.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm client.requests\_per\_minute is 400 now.
- Confirm the failure is still happening: rate-limit responses.
- Compare request rate with the documented limit.
- Check retry behaviour for amplification.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| rate-limit responses | 400% of the limit | about 80% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| the original error | 2 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: client.requests\_per\_minute = 80. In force until CHG-300.

Roll back if any of these happens:

- rate-limit responses is not below 85%
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set client.requests\_per\_minute on depot\_worker back to 400.
2. Confirm the running value is 400.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Extraction stays incomplete or late.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 2 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | was rate limited by a service it calls |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-300 changed client.requests\_per\_minute on depot\_worker from 80 to 400 |
| failure would not have happened otherwise | 0.20 of 0.20 | 80 requests per minute fit the stated limit of 100. 400 do not. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:03:00, first sign at 13:07:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#1`, `client.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `client.log`. Did depot\_worker actually fail? 3 record(s), 2 showing failure; 2 now cited (client.log\#2, client.log\#3). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `36d10923979139377d20e588e659958f8d3690ebf5a50add04377b31f4f062e9`
- Nothing was executed. Corroborix has no means of changing the investigated system.
