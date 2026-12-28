# Approval package: incident-01-1ac9fc3def, revision 1

**Package:** PKG-BCA7F217E6BC  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV3 (the alert is marked high; requests or capacity are affected)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

TF-12 changed resources.cpu on depot\_worker from 8 to 2. As a result, depot\_worker did not have enough compute capacity. Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:11:00Z (first) | depot\_worker | cpu\_utilization\_percent | resource use | 100.0 | 49.5 | 74.25 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:08:00Z: TF-12 changed resources.cpu on depot\_worker from 8 to 2. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:08:00Z: Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. (`changes.json#1`, `metrics.json#2`)
3. **Mechanism.** 2027-03-04T13:11:00Z: depot\_worker did not have enough compute capacity: depot\_worker: job aborted, CPU throttled at 100% for 600 s (`jobs.log#2`, `metrics.json#2`, `metrics.json#5`, `metrics.json#6`, `metrics.json#7`)
4. **Symptom.** 2027-03-04T13:24:00Z: The alert job\_aborted was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'cpu' can lead to this failure. |
| counterfactual | PASS | Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | TF-12 changed resources.cpu on depot\_worker from 8 to 2, and this caused it. | selected | Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. |  (`changes.json#1`, `jobs.log#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `jobs.log#2` and 1 more) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- TF-12 changed resources.cpu on depot\_worker from 8 to 2. (`changes.json#1`)
- depot\_worker did not have enough compute capacity: depot\_worker: job aborted, CPU throttled at 100% for 600 s (`jobs.log#2`, `metrics.json#2`, `metrics.json#5` and 2 more)
- The alert job\_aborted was raised. (`alert.json#1`)

**Concluded**

- TF-12 changed resources.cpu on depot\_worker from 8 to 2. As a result, depot\_worker did not have enough compute capacity. Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. (`changes.json#1`, `metrics.json#2`, `jobs.log#2` and 3 more)
- A change to 'cpu' can lead to this failure. (`changes.json#1`)
- Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. (`changes.json#1`, `metrics.json#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of depot\_worker
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set resources.cpu on depot\_worker back from 2 to 8.** (`changes.json#1`, `metrics.json#2`)

- Setting: resources.cpu on depot\_worker
- Now: 2
- Proposed: 8
- Basis: 8 is the value recorded before TF-12.

1. Confirm resources.cpu is still 2 on depot\_worker.
2. Change resources.cpu to 8 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 2 can be put back. (`changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before TF-12. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 2 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`jobs.log#2`)
- depot\_worker: cpu\_utilization\_percent went from 49.5 to 100. (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2.
- If not: Work queues up and downstream data arrives late.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm resources.cpu is 2 now.
- Confirm the failure is still happening: compute utilisation.
- Compare requested work with available workers over time.
- Check scaling limits and recent resizing.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| compute utilisation | 204% of the limit | about 51% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: resources.cpu = 8. In force until TF-12.

Roll back if any of these happens:

- compute utilisation is not below 85%
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set resources.cpu on depot\_worker back to 2.
2. Confirm the running value is 2.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Work queues up and downstream data arrives late.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | did not have enough compute capacity |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | TF-12 changed resources.cpu on depot\_worker from 8 to 2 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 4.1 (51% of the old limit of 8 was in use before the change) fits the old limit of 8 (51% used) but not the new limit of 2. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 7 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:08:00, first sign at 13:11:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 7 cited record(s) are. A clock may be wrong. (`changes.json#1`, `metrics.json#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | weaker | Same cause, HIGH to MEDIUM. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:metrics.json | weaker | Same cause, HIGH to MEDIUM. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `jobs.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (jobs.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.
4. Read `metrics.json`. Would it have failed without this change? 7 record(s); 4 now cited (metrics.json\#2, metrics.json\#5, metrics.json\#6). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `ae3c3d1111198604d2607d451a2d7e3f15cdef32a13f3b686b6b078a76c8b9f3`
- Nothing was executed. Corroborix has no means of changing the investigated system.
