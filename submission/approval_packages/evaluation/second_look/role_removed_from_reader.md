# Approval package: incident-09-88090e48b8, revision 1

**Package:** PKG-ED7FD8B1E50A  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high; 1 component(s) depend on it)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change and failed after it.

## Causal chain

1. **Trigger.** 2027-03-04T13:19:00Z: IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none. (`incident.json/changes#1`)
2. **Mechanism.** 2027-03-04T13:25:00Z: depot\_worker lost a permission it needs: 403 Forbidden: caller does not have storage.objects.get access to the bucket (`incident.json/logs#2`)
3. **Symptom.** 2027-03-04T13:27:00Z: The alert export\_failed was raised. (`incident.json/alert#1`)
4. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`incident.json/dependencies#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'iam' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`incident.json/changes#1`, `incident.json/logs#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on route\_enricher from 7 to 14, and this caused it. | rejected | route\_enricher has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`incident.json/changes#2`, `incident.json/logs#2` and 1 more) |  (`incident.json/changes#2`) |

## What is known

**Observed**

- IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none. (`incident.json/changes#1`)
- depot\_worker lost a permission it needs: 403 Forbidden: caller does not have storage.objects.get access to the bucket (`incident.json/logs#2`)
- The alert export\_failed was raised. (`incident.json/alert#1`)

**Concluded**

- IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change and failed after it. (`incident.json/changes#1`, `incident.json/logs#2`, `incident.json/alert#1` and 1 more)
- A change to 'iam' can lead to this failure. (`incident.json/changes#1`)
- depot\_worker worked before the change and failed after it. (`incident.json/changes#1`, `incident.json/logs#1`, `incident.json/logs#2`)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`incident.json/dependencies#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on route\_enricher from 7 to 14: route\_enricher has no known link to depot\_worker.; This kind of change does not lead to this failure. (`incident.json/changes#2`)

## Recommendation

**Set iam.role on depot\_worker back from none to storage.objectViewer.** (`incident.json/changes#1`, `incident.json/logs#1`, `incident.json/logs#2`)

- Setting: iam.role on depot\_worker
- Now: none
- Proposed: storage.objectViewer
- Basis: storage.objectViewer is the value recorded before IAM-77.

1. Confirm iam.role is still none on depot\_worker.
2. Change iam.role to storage.objectViewer through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:incident.json/changes. Check that source first.
- Reversibility, low: One recorded value changes, and none can be put back. (`incident.json/changes#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, low: 1 component(s) depend on depot\_worker. (`incident.json/dependencies#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before IAM-77. (`incident.json/changes#1`) |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`incident.json/changes#1`) |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`incident.json/dependencies#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | none can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`incident.json/logs#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: depot\_worker should stop failing this way: depot\_worker worked before the change and failed after it.
- If not: Every operation needing this permission keeps failing.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`incident.json/dependencies#1`)

### Validation

Before:

- Confirm iam.role is none now.
- Confirm the failure is still happening: permission-denied errors.
- Compare the identity's current roles with those at the last successful run.
- Check access audit logs for removals.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: iam.role = storage.objectViewer. In force until IAM-77.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set iam.role on depot\_worker back to none.
2. Confirm the running value is none.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Every operation needing this permission keeps failing.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | lost a permission it needs |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | IAM-77 changed iam.role on depot\_worker from storage.objectViewer to none |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:19:00, first sign at 13:25:00. (`incident.json/changes#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`incident.json/changes#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`incident.json/changes#1`, `incident.json/logs#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:incident.json/changes | abstains | The cause could no longer be established. |
| file:incident.json/dependencies | unchanged | Same cause and grade. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Investigation steps

1. Read `incident.json/alert`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `incident.json/logs`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (incident.json/logs\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `incident.json/changes`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (incident.json/changes\#1). Found what set off the failure.
4. Read `incident.json/dependencies`. What depends on the failing component? 1 record(s); 1 now cited (incident.json/dependencies\#1). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `bd2ef8271c9dd5b7f8de067e0cd0d55ff175905f9a30abf0668ee06244ec7fbc`
- Nothing was executed. Corroborix has no means of changing the investigated system.
