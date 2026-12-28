# Approval package: two-hop-column-dropped-dfc164cbb5, revision 1

**Package:** PKG-1A70DEF28695  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV2 (the alert is marked high; 1 downstream component(s) already failing; reported data may be wrong or missing)  
**Failure domain:** Schema or data-contract change  
**Decision:** PENDING

SCH-9 on depot\_worker: Remove dest\_postcode from export. As a result, invoice\_ingest received data without a column it expects. invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T13:13:00Z: SCH-9 on depot\_worker: Remove dest\_postcode from export. (`schema_history.json#1`)
2. **Mechanism.** 2027-03-04T13:19:00Z: invoice\_ingest received data without a column it expects: invoice\_ingest: column 'dest\_postcode' not found in input (`pipeline.log#3`)
3. **Impact.** 2027-03-04T13:23:00Z: route\_enricher was affected downstream: route\_enricher: upstream invoice\_ingest failed, no data to report (`pipeline.log#4`, `lineage.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | depot\_worker feeds invoice\_ingest. |
| compatibility | PASS | The error and the change both name dest\_postcode. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | SCH-9 on depot\_worker: Remove dest\_postcode from export, and this caused it. | selected | invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered. |  (`schema_history.json#1`, `pipeline.log#3` and 2 more) |  |

## What is known

**Observed**

- SCH-9 on depot\_worker: Remove dest\_postcode from export. (`schema_history.json#1`)
- invoice\_ingest received data without a column it expects: invoice\_ingest: column 'dest\_postcode' not found in input (`pipeline.log#3`)
- route\_enricher was affected downstream: route\_enricher: upstream invoice\_ingest failed, no data to report (`pipeline.log#4`, `lineage.json#2`)

**Concluded**

- SCH-9 on depot\_worker: Remove dest\_postcode from export. As a result, invoice\_ingest received data without a column it expects. invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered. (`schema_history.json#1`, `pipeline.log#3`, `pipeline.log#4` and 1 more)
- The error and the change both name dest\_postcode. (`schema_history.json#1`, `pipeline.log#3`)
- invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered. (`schema_history.json#1`, `pipeline.log#1`, `pipeline.log#3`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- a second origin that confirms the failure

## Recommendation

**Restore the data contract that SCH-9 changed on depot\_worker, or have invoice\_ingest accept both versions.** (`schema_history.json#1`, `pipeline.log#1`, `pipeline.log#3`)

- Basis: The earlier version is not in the evidence.

1. Review what SCH-9 changed: Remove dest\_postcode from export
2. Restore the data contract that SCH-9 changed on depot\_worker, or have invoice\_ingest accept both versions.
3. Rerun invoice\_ingest on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before SCH-9.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without file:lineage.json, file:schema\_history.json, invoice-ingest. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`schema_history.json#1`)
- Blast radius, low: 1 component(s) depend on invoice\_ingest. (`lineage.json#2`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on invoice\_ingest. (`lineage.json#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`schema_history.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`pipeline.log#3`)
- route\_enricher: 1 failure record(s). (`pipeline.log#4`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses route\_enricher may see old, slow or missing results.
- If applied: invoice\_ingest should work as it did before SCH-9.
- If not: New batches keep failing, or load with missing values.
- Components downstream: 1
- Already failing: route\_enricher (`pipeline.log#4`)

### Validation

Before:

- Confirm the failure is still happening: schema validation failures.
- Compare the expected contract with a masked sample of the received schema.
- Ask the producer which version changed the field.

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

- Limit of this rollback: It brings the present fault back: New batches keep failing, or load with missing values.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | received data without a column it expects |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | SCH-9 on depot\_worker: Remove dest\_postcode from export |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names dest\_postcode, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:13:00, first sign at 13:19:00. (`schema_history.json#1`)
- PASS: the cause is connected to the failure. depot\_worker feeds invoice\_ingest. (`lineage.json#1`)
- PASS: each effect is downstream. 1 effect(s), each reachable from invoice\_ingest.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`schema_history.json#1`, `pipeline.log#3` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:lineage.json | abstains | The cause could no longer be established. |
| file:schema\_history.json | abstains | The cause could no longer be established. |
| invoice-ingest | abstains | The cause could no longer be established. |
| route-enricher | weaker | Same cause, MEDIUM to NONE. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `pipeline.log`. Did route\_enricher actually fail? 4 record(s), 2 showing failure; 2 now cited (pipeline.log\#3, pipeline.log\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `schema\_history.json`. What set off the failure in invoice\_ingest? 1 record(s); none cited yet. Ruled out 1 other change(s).
4. Read `lineage.json`. What does invoice\_ingest depend on? 2 record(s); 1 now cited (lineage.json\#2). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `382d9332cf35123f8b642d16334a77efd79e36c7c33a568e13cd839cf933eb1c`
- Nothing was executed. Corroborix has no means of changing the investigated system.
