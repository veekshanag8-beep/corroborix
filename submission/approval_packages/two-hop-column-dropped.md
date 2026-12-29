# Approval package: two-hop-column-dropped-dfc164cbb5, revision 1

**Package:** PKG-47885BEB5E95  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** LOW (0.65)  
**Severity:** SEV2 (the alert is marked high; 1 downstream component(s) already failing; reported data may be wrong or missing)  
**Failure domain:** Schema or data-contract change  
**Decision:** PENDING

invoice\_ingest is failing: invoice\_ingest: column 'dest\_postcode' not found in input. SCH-9 on depot\_worker: Remove dest\_postcode from export is the likeliest cause, because invoice\_ingest worked before it and failed after it. The error does not say how, so this is not proved.

## Causal chain

1. **Trigger.** 2027-03-04T13:13:00Z: SCH-9 on depot\_worker: Remove dest\_postcode from export. (`schema_history.json#1`)
2. **Mechanism.** 2027-03-04T13:19:00Z: invoice\_ingest received data without a column it expects: invoice\_ingest: column 'dest\_postcode' not found in input (`pipeline.log#3`)
3. **Impact.** 2027-03-04T13:23:00Z: route\_enricher was affected downstream: route\_enricher: upstream invoice\_ingest failed, no data to report (`pipeline.log#4`, `lineage.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | depot\_worker feeds invoice\_ingest. |
| compatibility | PASS | The error and the change both name dest\_postcode. Only a description says where or for whom the change was made. The environment on record, the old and the new value, or its diff together with a deployment status would settle that. |
| counterfactual | SUPPORTED | invoice\_ingest worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | SCH-9 on depot\_worker: Remove dest\_postcode from export, and this caused it. | leading | invoice\_ingest worked before the change and failed after it. |  (`schema_history.json#1`, `pipeline.log#3` and 2 more) |  |

## What is known

**Observed**

- SCH-9 on depot\_worker: Remove dest\_postcode from export. (`schema_history.json#1`)
- invoice\_ingest received data without a column it expects: invoice\_ingest: column 'dest\_postcode' not found in input (`pipeline.log#3`)
- route\_enricher was affected downstream: route\_enricher: upstream invoice\_ingest failed, no data to report (`pipeline.log#4`, `lineage.json#2`)

**Concluded**

- invoice\_ingest is failing: invoice\_ingest: column 'dest\_postcode' not found in input. SCH-9 on depot\_worker: Remove dest\_postcode from export is the likeliest cause, because invoice\_ingest worked before it and failed after it. The error does not say how, so this is not proved. (`schema_history.json#1`, `pipeline.log#3`, `pipeline.log#4` and 1 more)
- The error and the change both name dest\_postcode. Only a description says where or for whom the change was made. The environment on record, the old and the new value, or its diff together with a deployment status would settle that. (`schema_history.json#1`, `pipeline.log#3`)
- invoice\_ingest worked before the change and failed after it. (`schema_history.json#1`, `pipeline.log#1`, `pipeline.log#3`)

**Taken for granted**

- Clocks of different sources agree to within 5 minutes. A smaller gap between two sources does not prove an order.
- The retrieved dependencies are complete.

**Not known**

- whether SCH-9 was carried out in production: its deployment status, the old and the new value, or its diff
- what SCH-9 did: a measurement from before and after it, or an error that names what it changed
- a second origin that confirms the failure

## Recommendation

No change is recommended. A change is suspected, but the evidence does not show how it caused the failure.

1. Compare the expected contract with a masked sample of the received schema.
2. Ask the producer which version changed the field.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`pipeline.log#3`)
- route\_enricher: 1 failure record(s). (`pipeline.log#4`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses route\_enricher may see old, slow or missing results.
- If applied: No system changes.
- If not: New batches keep failing, or load with missing values.
- Components downstream: 1
- Already failing: route\_enricher (`pipeline.log#4`)

## Check of the plan

Result: **not applicable**. If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis.


## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | received data without a column it expects |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | SCH-9 on depot\_worker: Remove dest\_postcode from export |
| failure would not have happened otherwise | 0.10 of 0.20 | invoice\_ingest worked before the change and failed after it. |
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
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:lineage.json | abstains | The cause could no longer be established. |
| file:schema\_history.json | abstains | The cause could no longer be established. |
| invoice-ingest | abstains | The cause could no longer be established. |
| route-enricher | weaker | Same cause, LOW to NONE. |

## Missing evidence

- whether SCH-9 was carried out in production: its deployment status, the old and the new value, or its diff
- what SCH-9 did: a measurement from before and after it, or an error that names what it changed
- a second origin that confirms the failure

## Investigation steps

Adaptive selection over a frozen evidence capture. Everything was captured before the first step. The loop chose which of it to read, and fetched nothing new from the investigated system.

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `pipeline.log`. Did route\_enricher actually fail? 4 record(s), 2 showing failure; 2 now cited (pipeline.log\#3, pipeline.log\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `lineage.json`. What does invoice\_ingest depend on? 2 record(s); 1 now cited (lineage.json\#2). Consistent with the explanation; no change to its grade.
4. Read `schema\_history.json`. What set off the failure in invoice\_ingest? 1 record(s); 1 now cited (schema\_history.json\#1). Found what set off the failure.

Every readable source was read. Reads: 4 in this round, 4 of at most 25 for the whole case.

### How the explanations changed

- Something not in the evidence set off the failure of invoice\_ingest. Unresolved (step 2), then withdrawn (step 3).
- depot\_worker failed first and passed the problem on to invoice\_ingest. Unresolved (step 3), then withdrawn (step 4).
- SCH-9 on depot\_worker: Remove dest\_postcode from export, and this caused it. Leading (step 4).

### Still open

- Would it have failed without this change?
- Everything about the failure comes from one origin (invoice-ingest). Does another agree?
- Only one origin records the change. Did it really take effect?
- The diagnosis rests on file:lineage.json, file:schema\_history.json, invoice-ingest. Does anything else agree?

### Doubts about the times

- 2 event(s) follow another so closely, by another clock, that their order is not known.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `645e870093b4eabc554ff9da4c4c06a292a8735e8fa74aab230bcd05b575e16f`
- Nothing was executed. Corroborix has no means of changing the investigated system.
