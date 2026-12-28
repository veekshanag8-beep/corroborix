# Approval package: incident-10-cf145505d4, revision 1

**Package:** PKG-18A70F17425D  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Cloud service degradation or misconfiguration  
**Decision:** PENDING

depot\_worker exceeded a cloud quota because jobs\_in\_flight grew from 41 to 100 with no change recorded.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:11:00Z (first) | depot\_worker | jobs\_in\_flight | deviation | 100.0 | 41.0 | 61.5 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:19:00Z: jobs\_in\_flight grew from 41 to 100 with no change recorded. (`metrics.json#1`, `metrics.json#6`)
2. **Mechanism.** 2027-03-04T13:19:00Z: depot\_worker exceeded a cloud quota: Quota exceeded: Your project exceeded quota for concurrent queries. For more information, see https://cloud.google.com/bigquery (`jobs.jsonl#1`)
3. **Symptom.** 2027-03-04T13:11:00Z: depot\_worker: jobs\_in\_flight moved from 41 to 100 (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)
4. **Symptom.** 2027-03-04T13:21:00Z: The alert query\_errors was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | depot\_worker received more work than its limit allows. | selected | jobs\_in\_flight grew from 41 to 100 with no change recorded. |  (`metrics.json#1`, `metrics.json#6`) |  |

## What is known

**Observed**

- jobs\_in\_flight grew from 41 to 100 with no change recorded. (`metrics.json#1`, `metrics.json#6`)
- depot\_worker exceeded a cloud quota: Quota exceeded: Your project exceeded quota for concurrent queries. For more information, see https://cloud.google.com/bigquery (`jobs.jsonl#1`)
- depot\_worker: jobs\_in\_flight moved from 41 to 100 (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)
- The alert query\_errors was raised. (`alert.json#1`)

**Concluded**

- depot\_worker exceeded a cloud quota because jobs\_in\_flight grew from 41 to 100 with no change recorded. (`metrics.json#1`, `metrics.json#6`, `jobs.jsonl#1` and 3 more)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Recommendation

**Reduce demand on depot\_worker, or ask for a limit above the observed 100.** (`metrics.json#1`, `metrics.json#6`)

- Setting: jobs\_in\_flight on depot\_worker
- Now: 100.0
- Basis: Observed demand. The evidence does not contain an approved new limit.

1. Find which caller grew.
2. Spread or batch its requests, or request a higher limit.

You need to decide:

- Is the growth from 41 to 100 expected?
- What new limit is acceptable?

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:metrics.json. Check that source first.
- Reversibility, medium: The step affects data or access, so keep the original until it is validated.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`jobs.jsonl#1`)
- depot\_worker: jobs\_in\_flight went from 41 to 100. (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: Requests should fit the limit again.
- If not: Every job sharing this quota is at risk.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm jobs\_in\_flight is 100.0 now.
- Confirm the failure is still happening: quota utilisation.
- Compare usage with the quota in the same project and region.
- Find which job's usage grew.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| jobs\_in\_flight on depot\_worker | 100 | near 41, its level before the incident | at most 61.5 | above 61.5 | Derived from the retrieved samples. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- jobs\_in\_flight on depot\_worker is not at most 61.5
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Every job sharing this quota is at risk.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | exceeded a cloud quota |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | demand grew |
| failure would not have happened otherwise | 0.10 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.00 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 6 cited record(s) are. A clock may be wrong. (`metrics.json#1`, `metrics.json#6` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:metrics.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `jobs.jsonl`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (jobs.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
4. Read `metrics.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 7 record(s); 4 now cited (metrics.json\#1, metrics.json\#6, metrics.json\#2). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `dc4ead848c35bab3dba9229e29a5fa192eb6f3e83e38443f97cfcb2eb8cf24a7`
- Nothing was executed. Corroborix has no means of changing the investigated system.
