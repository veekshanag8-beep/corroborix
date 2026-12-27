# Approval package: two-incidents-67fb568fa7, revision 1

**Verdict:** confirmed incident  
**Confidence:** HIGH (0.90)  
**Severity:** SEV3 (the alert is marked high; runs are failing outright)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

CHG-11 on depot\_worker: Revoked role on yard\_mart. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change. The failure names yard\_mart, which this change altered. Separate problems were also found: invoice\_ingest (framework or application-code defect).

# Incident 1: depot\_worker

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: CHG-11 on depot\_worker: Revoked role on yard\_mart. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:07:00Z: depot\_worker lost a permission it needs: permission denied: missing role on dataset yard\_mart (`logs/all.jsonl#1`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name yard\_mart. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names yard\_mart, which this change altered. |

## Changes that do not explain this failure

- CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Restore the access that CHG-11 removed from depot\_worker.** (`changes.json#1`, `runs.json#1`, `logs/all.jsonl#1`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-11 changed: Revoked role on yard\_mart
2. Restore the access that CHG-11 removed from depot\_worker.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before CHG-11.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

### Impact

- If applied: depot\_worker should work as it did before CHG-11.
- If not: Every operation needing this permission keeps failing.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: permission-denied errors.
- Compare the identity's current roles with those at the last successful run.
- Check access audit logs for removals.

After:

| Measure | Expect | Pass if | Basis |
|---|---|---|---|
| runs of depot\_worker | success | the next 2 runs succeed | Run history was used in the diagnosis. |
| the original error | none | 0 occurrences | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | lost a permission it needs |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-11 on depot\_worker: Revoked role on yard\_mart |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names yard\_mart, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

# Incident 2: invoice\_ingest

## Causal chain

1. **Trigger.** 2027-03-04T12:58:00Z: CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:06:00Z: invoice\_ingest crashed on an unhandled code error: NullPointerException in build\_label (`logs/all.jsonl#2`, `runs.json#4`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to invoice\_ingest itself. |
| compatibility | PASS | The error and the change both name build\_label. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names build\_label, which this change altered. |

## Changes that do not explain this failure

- CHG-11 on depot\_worker: Revoked role on yard\_mart: depot\_worker has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Roll back CHG-12 on invoice\_ingest.** (`changes.json#2`, `runs.json#3`, `logs/all.jsonl#2`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-12 changed: Release 3.0: rewrite build\_label
2. Prepare a rollback through the normal release process.
3. Rerun invoice\_ingest on the failed input only after the change is live.

You need to decide:

- Find the last version of invoice\_ingest that worked before CHG-12.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

### Impact

- If applied: invoice\_ingest should work as it did before CHG-12.
- If not: The same input keeps crashing the component.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: unhandled exceptions.
- Compare the failing function with the last release that worked.
- Reproduce with a masked copy of the failing input.

After:

| Measure | Expect | Pass if | Basis |
|---|---|---|---|
| runs of invoice\_ingest | success | the next 2 runs succeed | Run history was used in the diagnosis. |
| the original error | none | 0 occurrences | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Roll back if any of these happens:

- runs of invoice\_ingest: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names build\_label, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/all.jsonl`. Did depot\_worker actually fail? 2 record(s), 2 showing failure; 2 now cited (logs/all.jsonl\#1, logs/all.jsonl\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 2 now cited (changes.json\#1, changes.json\#2). Found what set off the failure.
4. Read `runs.json`. Would it have failed without this change? 4 record(s), 2 showing failure; 2 now cited (runs.json\#2, runs.json\#4). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `65f04b16b75527998cc2def59f67c7f92334eec8d20fed06119bcd61e37f46d5`
- Nothing was executed. Corroborix has no means of changing the investigated system.
