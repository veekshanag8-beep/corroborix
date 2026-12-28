# Approval package: incident-01-835464291e, revision 1

**Package:** PKG-C81E9DC287A8  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (1 downstream component(s) already failing; runs are failing outright)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

D-5 on depot\_worker: REVOKE SELECT ON raw\_events. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change. The failure names raw\_events, which this change altered.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:01:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |
| 2027-03-04T13:39:00Z | invoice\_ingest | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:51:00Z: D-5 on depot\_worker: REVOKE SELECT ON raw\_events. (`incident.json/deployments#1`)
2. **Mechanism.** 2027-03-04T12:59:00Z: depot\_worker lost a permission it needs: psycopg2.errors.InsufficientPrivilege: permission denied for table raw\_events (`incident.json/logs#2`, `incident.json/job_runs#2`)
3. **Impact.** 2027-03-04T13:37:00Z: invoice\_ingest was affected downstream: airflow.exceptions.AirflowSensorTimeout: Sensor has timed out; run duration of 3600 seconds. Waiting for partition from depot\_worker (`incident.json/logs#1`, `incident.json/dependencies#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name raw\_events. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names raw\_events, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | D-5 on depot\_worker: REVOKE SELECT ON raw\_events, and this caused it. | selected | depot\_worker worked before the change. The failure names raw\_events, which this change altered. |  (`incident.json/deployments#1`, `incident.json/logs#2` and 1 more) |  |

## What is known

**Observed**

- D-5 on depot\_worker: REVOKE SELECT ON raw\_events. (`incident.json/deployments#1`)
- depot\_worker lost a permission it needs: psycopg2.errors.InsufficientPrivilege: permission denied for table raw\_events (`incident.json/logs#2`, `incident.json/job_runs#2`)
- invoice\_ingest was affected downstream: airflow.exceptions.AirflowSensorTimeout: Sensor has timed out; run duration of 3600 seconds. Waiting for partition from depot\_worker (`incident.json/logs#1`, `incident.json/dependencies#1`)

**Concluded**

- D-5 on depot\_worker: REVOKE SELECT ON raw\_events. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change. The failure names raw\_events, which this change altered. (`incident.json/deployments#1`, `incident.json/logs#2`, `incident.json/job_runs#2` and 2 more)
- The error and the change both name raw\_events. (`incident.json/deployments#1`, `incident.json/logs#2`)
- depot\_worker worked before the change. The failure names raw\_events, which this change altered. (`incident.json/deployments#1`, `incident.json/job_runs#1`, `incident.json/logs#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

## Recommendation

**Restore the access that D-5 removed from depot\_worker.** (`incident.json/deployments#1`, `incident.json/job_runs#1`, `incident.json/logs#2`)

- Basis: The earlier version is not in the evidence.

1. Review what D-5 changed: REVOKE SELECT ON raw\_events
2. Restore the access that D-5 removed from depot\_worker.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before D-5.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:incident.json/deployments. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`incident.json/deployments#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, low: 1 component(s) depend on depot\_worker. (`incident.json/dependencies#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`incident.json/deployments#1`) |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`incident.json/dependencies#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`incident.json/deployments#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`incident.json/job_runs#2`)
- invoice\_ingest: 1 of 2 recorded run(s) failed. (`incident.json/job_runs#4`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: depot\_worker should work as it did before D-5.
- If not: Every operation needing this permission keeps failing.
- Components downstream: 1
- Already failing: invoice\_ingest (`incident.json/logs#1`)

### Validation

Before:

- Confirm the failure is still happening: permission-denied errors.
- Compare the identity's current roles with those at the last successful run.
- Check access audit logs for removals.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Every operation needing this permission keeps failing.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | lost a permission it needs |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | D-5 on depot\_worker: REVOKE SELECT ON raw\_events |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names raw\_events, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:51:00, first sign at 12:59:00. (`incident.json/deployments#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`incident.json/deployments#1`)
- PASS: each effect is downstream. 1 effect(s), each reachable from depot\_worker.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`incident.json/deployments#1`, `incident.json/logs#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:incident.json/dependencies | unchanged | Same cause and grade. |
| file:incident.json/deployments | abstains | The cause could no longer be established. |
| file:incident.json/job\_runs | weaker | Same cause, HIGH to MEDIUM. |
| invoice-ingest | unchanged | Same cause and grade. |

## Investigation steps

1. Read `incident.json/incident`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `incident.json/logs`. Did invoice\_ingest actually fail? 2 record(s), 2 showing failure; 2 now cited (incident.json/logs\#2, incident.json/logs\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `incident.json/deployments`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (incident.json/deployments\#1). Found what set off the failure.
4. Read `incident.json/job\_runs`. Would it have failed without this change? 4 record(s), 2 showing failure; 1 now cited (incident.json/job\_runs\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.
5. Read `incident.json/dependencies`. What depends on the failing component? 1 record(s); 1 now cited (incident.json/dependencies\#1). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `425906ac1cd7982017b34f65b7262a2ef3f56784de4040a558ec791c53007486`
- Nothing was executed. Corroborix has no means of changing the investigated system.
