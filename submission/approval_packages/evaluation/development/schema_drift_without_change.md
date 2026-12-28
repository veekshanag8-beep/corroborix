# Approval package: incident-08-4c5ba166d5, revision 1

**Package:** PKG-FB05DB5228CB  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV3 (the alert is marked high; reported data may be wrong or missing)  
**Failure domain:** Schema or data-contract change  
**Decision:** PENDING

invoice\_ingest received data without a column it expects: received schema: missing declared\_value. The expected and received schemas differ directly.

## Causal chain

1. **Trigger.** 2027-03-04T13:09:00Z: The expected and received schemas differ directly. (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3`)
2. **Mechanism.** 2027-03-04T13:09:00Z: invoice\_ingest received data without a column it expects: received schema: missing declared\_value (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3`, `schema.json#4`, `schema.json#5`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert transform\_failed was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The expected and received schemas differ directly. | selected | The evidence states it directly. |  (`logs/transform.jsonl#1`, `schema.json#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to invoice\_ingest. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `logs/transform.jsonl#1`) |  (`changes.json#1`) |
| H3 | invoice\_ingest received a column with a different type. | less likely | The evidence matches the selected explanation better. |  (`logs/transform.jsonl#1`) |  |

## What is known

**Observed**

- The expected and received schemas differ directly. (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3`)
- invoice\_ingest received data without a column it expects: received schema: missing declared\_value (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3` and 2 more)
- The alert transform\_failed was raised. (`alert.json#1`)

**Concluded**

- invoice\_ingest received data without a column it expects: received schema: missing declared\_value. The expected and received schemas differ directly. (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3` and 3 more)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Agree the changed fields with the producer, and have invoice\_ingest reject or map them until then. Fields: declared\_value.** (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Send the producer the exact field differences.
2. Hold affected batches outside the main table.
3. Update the contract only after both sides agree.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without file:schema.json. Check that source first.
- Reversibility, medium: The step affects data or access, so keep the original until it is validated.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`logs/transform.jsonl#1`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: Affected batches wait instead of failing or loading wrongly.
- If not: New batches keep failing, or load with missing values.
- Components downstream: unknown. The evidence has no dependency map.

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
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | received data without a column it expects |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The expected and received schemas differ directly. |
| failure would not have happened otherwise | 0.15 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.05 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`logs/transform.jsonl#1`, `alert.json#1`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:schema.json | abstains | The cause could no longer be established. |
| invoice-ingest | weaker | Same cause, HIGH to NONE. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/transform.jsonl`. Did invoice\_ingest actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/transform.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in invoice\_ingest? 1 record(s); none cited yet. Ruled out 1 other change(s).
4. Read `schema.json`. What set off the failure in invoice\_ingest? 5 record(s); 4 now cited (schema.json\#2, schema.json\#3, schema.json\#4). The leading explanation changed.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `dd539d5da16ce4b0942c273a82a4605d3f30770929b88ad1a46624232137bf32`
- Nothing was executed. Corroborix has no means of changing the investigated system.
