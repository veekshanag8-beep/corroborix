# Approval package: incident-03-baa76997ab, revision 1

**Package:** PKG-6C5FD8DDF208  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** SQL or transformation error  
**Decision:** PENDING

MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING. As a result, invoice\_ingest failed to convert a value in a SQL transformation. invoice\_ingest worked before the change. The failure names event\_time, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T13:15:00Z: MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING. (`schema_changes.json#1`)
2. **Mechanism.** 2027-03-04T13:20:00Z: invoice\_ingest failed to convert a value in a SQL transformation: invoice\_ingest: Cannot cast STRING to TIMESTAMP for column event\_time in input from depot\_worker (`loader.log#2`)
3. **Symptom.** 2027-03-04T13:21:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 5 min before the first failure. |
| place | PASS | depot\_worker feeds invoice\_ingest. |
| compatibility | PASS | The error and the change both name event\_time. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names event\_time, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING, and this caused it. | selected | invoice\_ingest worked before the change. The failure names event\_time, which this change altered. |  (`schema_changes.json#1`, `loader.log#2` and 2 more) |  |

## What is known

**Observed**

- MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING. (`schema_changes.json#1`)
- invoice\_ingest failed to convert a value in a SQL transformation: invoice\_ingest: Cannot cast STRING to TIMESTAMP for column event\_time in input from depot\_worker (`loader.log#2`)
- The alert load\_failed was raised. (`alert.json#1`)

**Concluded**

- MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING. As a result, invoice\_ingest failed to convert a value in a SQL transformation. invoice\_ingest worked before the change. The failure names event\_time, which this change altered. (`schema_changes.json#1`, `loader.log#2`, `alert.json#1`)
- The error and the change both name event\_time. (`schema_changes.json#1`, `loader.log#2`)
- invoice\_ingest worked before the change. The failure names event\_time, which this change altered. (`schema_changes.json#1`, `loader.log#1`, `loader.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- a second origin that confirms the failure

## Recommendation

**Set event\_time.type on depot\_worker back from STRING to TIMESTAMP.** (`schema_changes.json#1`, `loader.log#1`, `loader.log#2`)

- Setting: event\_time.type on depot\_worker
- Now: STRING
- Proposed: TIMESTAMP
- Basis: TIMESTAMP is the value recorded before MR-55.

1. Confirm event\_time.type is still STRING on depot\_worker.
2. Change event\_time.type to TIMESTAMP through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without file:schema\_changes.json, invoice-ingest. Check that source first.
- Reversibility, low: One recorded value changes, and STRING can be put back. (`schema_changes.json#1`)
- Blast radius, low: 0 component(s) depend on invoice\_ingest.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before MR-55. (`schema_changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | low | 0 component(s) depend on invoice\_ingest. (`lineage.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | STRING can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`loader.log#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should stop failing this way: invoice\_ingest worked before the change. The failure names event\_time, which this change altered.
- If not: The transformation keeps stopping at the first bad value.
- Components downstream: 0

### Validation

Before:

- Confirm event\_time.type is STRING now.
- Confirm the failure is still happening: conversion errors.
- Count the source values that do not match the target type.
- Compare the current query with the last version that succeeded.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: event\_time.type = TIMESTAMP. In force until MR-55.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set event\_time.type on depot\_worker back to STRING.
2. Confirm the running value is STRING.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: The transformation keeps stopping at the first bad value.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | failed to convert a value in a SQL transformation |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | MR-55 changed event\_time.type on depot\_worker from TIMESTAMP to STRING |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names event\_time, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:15:00, first sign at 13:20:00. (`schema_changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker feeds invoice\_ingest. (`lineage.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`schema_changes.json#1`, `loader.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:schema\_changes.json | abstains | The cause could no longer be established. |
| invoice-ingest | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `loader.log`. Did invoice\_ingest actually fail? 2 record(s), 1 showing failure; 1 now cited (loader.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `schema\_changes.json`. What set off the failure in invoice\_ingest? 1 record(s); 1 now cited (schema\_changes.json\#1). Found what set off the failure.
4. Read `lineage.json`. What depends on the failing component? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `d4fd1cbd782ad330bd6321b30754844c3fa0d1c54d3b24b4d77705393841f7a4`
- Nothing was executed. Corroborix has no means of changing the investigated system.
