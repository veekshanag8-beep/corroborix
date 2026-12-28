# Approval package: incident-03-81f09a1bbf, revision 1

**Package:** PKG-818B76975F9B  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high; reported data may be wrong or missing)  
**Failure domain:** Data quality or unexpected source data  
**Decision:** PENDING

c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model. As a result, depot\_worker loaded duplicate records. The failure names order\_id, which this change altered. No earlier success was retrieved.

## Causal chain

1. **Trigger.** 2027-03-04T13:12:00Z: c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model. (`git_log.json#1`)
2. **Mechanism.** 2027-03-04T13:29:00Z: depot\_worker loaded duplicate records: depot\_worker: Failure in test unique\_order\_id: Got 4812 results, configured to fail if != 0. Duplicate keys found in order\_id (`dbt.log#2`)
3. **Symptom.** 2027-03-04T13:30:00Z: The alert dbt\_test\_failure was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 17 min before the first failure. |
| place | PASS | The change and the failure name each other's component (None, depot\_worker). |
| compatibility | PASS | The error and the change both name order\_id. |
| counterfactual | SUPPORTED | The failure names order\_id, which this change altered. No earlier success was retrieved. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model, and this caused it. | selected | The failure names order\_id, which this change altered. No earlier success was retrieved. |  (`git_log.json#1`, `dbt.log#2`) |  |
| H2 | beef002: docs: fix typo in readme, and this caused it. | rejected | The change has no known link to depot\_worker. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`git_log.json#2`, `dbt.log#2`) |  (`git_log.json#2`) |

## What is known

**Observed**

- c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model. (`git_log.json#1`)
- depot\_worker loaded duplicate records: depot\_worker: Failure in test unique\_order\_id: Got 4812 results, configured to fail if != 0. Duplicate keys found in order\_id (`dbt.log#2`)
- The alert dbt\_test\_failure was raised. (`alert.json#1`)

**Concluded**

- c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model. As a result, depot\_worker loaded duplicate records. The failure names order\_id, which this change altered. No earlier success was retrieved. (`git_log.json#1`, `dbt.log#2`, `alert.json#1`)
- The error and the change both name order\_id. (`git_log.json#1`, `dbt.log#2`)
- The failure names order\_id, which this change altered. No earlier success was retrieved. (`git_log.json#1`, `dbt.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- beef002: docs: fix typo in readme: The change has no known link to depot\_worker.; This kind of change does not lead to this failure. (`git_log.json#2`)

## Recommendation

**Roll back c0ffee1 on depot\_worker.** (`git_log.json#1`, `dbt.log#2`)

- Basis: The earlier version is not in the evidence.

1. Review what c0ffee1 changed: depot\_worker: drop dedup step on order\_id to speed up the model
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before c0ffee1.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:git\_log.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`git_log.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`git_log.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`dbt.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before c0ffee1.
- If not: Totals stay overstated.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: duplicate rate.
- Count duplicates by key and load.
- Check for a retried or replayed load.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Totals stay overstated.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | loaded duplicate records |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | c0ffee1: depot\_worker: drop dedup step on order\_id to speed up the model |
| failure would not have happened otherwise | 0.10 of 0.20 | The failure names order\_id, which this change altered. No earlier success was retrieved. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 3 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:12:00, first sign at 13:29:00. (`git_log.json#1`)
- WARN: the cause is connected to the failure. Only their wording connects them. No dependency was retrieved. (`git_log.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 3 cited record(s) are. A clock may be wrong. (`git_log.json#1`, `dbt.log#2` and 1 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:git\_log.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `dbt.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (dbt.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `git\_log.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 2 record(s); 1 now cited (git\_log.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `927c501614f3c662bbe4d992a6671c3fef17c8f90ac2cd326214895ed6d369d1`
- Nothing was executed. Corroborix has no means of changing the investigated system.
