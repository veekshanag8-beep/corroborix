# Approval package: incident-12-037ebf84f6, revision 1

**Package:** PKG-25356E97AF5E  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Data pipeline failure  
**Decision:** PENDING

invoice\_ingest ran without upstream data that had not arrived, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:41:00Z: invoice\_ingest ran without upstream data that had not arrived: invoice\_ingest: input partition from depot\_worker not found, freshness SLA missed by 45 minutes (`scheduler.log#1`)
2. **Symptom.** 2027-03-04T13:42:00Z: The alert data\_freshness was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | depot\_worker failed first and passed the problem on to invoice\_ingest. | unresolved | Nothing retrieved shows how depot\_worker was doing at the time. Missing: Runs, logs or traces of depot\_worker from when it began. |  |  |

## What is known

**Observed**

- invoice\_ingest ran without upstream data that had not arrived: invoice\_ingest: input partition from depot\_worker not found, freshness SLA missed by 45 minutes (`scheduler.log#1`)
- The alert data\_freshness was raised. (`alert.json#1`)

**Concluded**

- invoice\_ingest ran without upstream data that had not arrived, but what set this off is not established. (`scheduler.log#1`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- Runs, logs or traces of depot\_worker from when it began
- change or deployment history
- what changed for invoice\_ingest before the first failure
- a second origin that confirms the failure

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Compare the arrival time of the input with its schedule.
2. Check the producing job's last run.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`scheduler.log#1`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Consumers keep reading old or partial data.
- Components downstream: 0

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran without upstream data that had not arrived |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.00 of 0.15 | no trigger established |
| failure would not have happened otherwise | 0.00 of 0.20 | no trigger to test |
| trigger seen by a second origin | 0.00 of 0.10 | no trigger established |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 2 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`scheduler.log#1`, `alert.json#1`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.40.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| invoice-ingest | abstains | The cause could no longer be established. |

## Missing evidence

- change or deployment history
- what changed for invoice\_ingest before the first failure
- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `scheduler.log`. Did invoice\_ingest actually fail? 1 record(s), 1 showing failure; 1 now cited (scheduler.log\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `dependencies.json`. What does invoice\_ingest depend on? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
4. Read `runs.json`. Everything about the failure comes from one origin (invoice-ingest). Does another agree? 2 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `a39d064949b8309e278bcd6f690ee3eec601c4cb82250b4cacb0108f05e732f1`
- Nothing was executed. Corroborix has no means of changing the investigated system.
