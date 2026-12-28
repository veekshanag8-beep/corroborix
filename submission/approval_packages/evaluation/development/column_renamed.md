# Approval package: incident-07-09476de1df, revision 1

**Package:** PKG-3A2F19B5BCA7  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; reported data may be wrong or missing; runs are failing outright)  
**Failure domain:** Schema or data-contract change  
**Decision:** PENDING

CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams. As a result, invoice\_ingest received data without a column it expects. invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:11:00Z (first) | invoice\_ingest | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:00:00Z: CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:09:00Z: invoice\_ingest received data without a column it expects: received schema: missing weight\_kg; new weight\_grams (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3`, `schema.json#4`, `schema.json#5` and 1 more)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert transform\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 9 min before the first failure. |
| place | PASS | depot\_worker feeds invoice\_ingest. |
| compatibility | PASS | The error and the change both name weight\_kg. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams, and this caused it. | selected | invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered. |  (`changes.json#2`, `logs/transform.jsonl#1` and 2 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to invoice\_ingest. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/transform.jsonl#1` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams. (`changes.json#2`)
- invoice\_ingest received data without a column it expects: received schema: missing weight\_kg; new weight\_grams (`logs/transform.jsonl#1`, `schema.json#2`, `schema.json#3` and 3 more)
- The alert transform\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams. As a result, invoice\_ingest received data without a column it expects. invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered. (`changes.json#2`, `logs/transform.jsonl#1`, `schema.json#2` and 3 more)
- The error and the change both name weight\_kg. (`changes.json#2`, `logs/transform.jsonl#1`)
- invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered. (`changes.json#2`, `runs.json#1`, `logs/transform.jsonl#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Restore the data contract that CHG-61 changed on depot\_worker, or have invoice\_ingest accept both versions.** (`changes.json#2`, `runs.json#1`, `logs/transform.jsonl#1`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-61 changed: Producer release renamed weight\_kg to weight\_grams
2. Restore the data contract that CHG-61 changed on depot\_worker, or have invoice\_ingest accept both versions.
3. Rerun invoice\_ingest on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before CHG-61.

### Risk: high

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, high: Without file:changes.json, invoice-ingest, a different cause would be named.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#2`)
- Blast radius, low: 0 component(s) depend on invoice\_ingest.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | low | 0 component(s) depend on invoice\_ingest. (`topology.json#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`changes.json#2`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should work as it did before CHG-61.
- If not: New batches keep failing, or load with missing values.
- Components downstream: 0

### Validation

Before:

- Confirm the failure is still happening: schema validation failures.
- Compare the expected contract with a masked sample of the received schema.
- Ask the producer which version changed the field.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of invoice\_ingest | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- runs of invoice\_ingest: not met (the next 2 runs succeed)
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
| mechanism seen by a second origin | 0.15 of 0.15 | 3 distinct recorded origin(s) for 3 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-61 on depot\_worker: Producer release renamed weight\_kg to weight\_grams |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names weight\_kg, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 10 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:00:00, first sign at 13:09:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker feeds invoice\_ingest. (`topology.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `logs/transform.jsonl#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:changes.json | changes | A different answer would be given: invoice\_ingest received data without a column it expects: received schema: missing weight\_kg; new weight\_grams. The expected and received schemas differ directl |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |
| file:schema.json | unchanged | Same cause and grade. |
| invoice-ingest | changes | A different answer would be given: invoice\_ingest received data without a column it expects: received schema: missing weight\_kg; new weight\_grams. The expected and received schemas differ directl |

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/transform.jsonl`. Did invoice\_ingest actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/transform.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in invoice\_ingest? 2 record(s); none cited yet. Ruled out 2 other change(s).
4. Read `schema.json`. What set off the failure in invoice\_ingest? 5 record(s); 4 now cited (schema.json\#2, schema.json\#3, schema.json\#4). Found what set off the failure.
5. Read `topology.json`. What depends on the failing component? 1 record(s); none cited yet. The leading explanation changed.
6. Read `runs.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `0762f3468c38721aa7285cf67ed3acaf359d69241d13552922d300ac96a57ef1`
- Nothing was executed. Corroborix has no means of changing the investigated system.
