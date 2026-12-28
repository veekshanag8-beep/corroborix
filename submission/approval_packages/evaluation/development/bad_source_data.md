# Approval package: incident-14-bb5df038c4, revision 1

**Package:** PKG-172AB578FD01  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (0.80)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; requests or capacity are affected; 1 component(s) depend on it; reported data may be wrong or missing)  
**Failure domain:** Data quality or unexpected source data  
**Decision:** PENDING

depot\_worker received source data with missing or invalid values: check=not\_null(postcode), component=depot\_worker, timestamp=2027-03-04T13:09:00Z, status=FAILED, observed=0.41, expected=0.01. The source data itself failed its checks, and none of the changes retrieved explains it.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T12:59:00Z (first) | depot\_worker | postcode\_null\_rate | error rate | 0.41 | 0.01 | 0.06 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: The source data itself failed its checks, and none of the changes retrieved explains it. (`quality.json#1`, `metrics.json#2`, `metrics.json#5`)
2. **Mechanism.** 2027-03-04T12:59:00Z: depot\_worker received source data with missing or invalid values: check=not\_null(postcode), component=depot\_worker, timestamp=2027-03-04T13:09:00Z, status=FAILED, observed=0.41, expected=0.01 (`quality.json#1`, `metrics.json#2`, `metrics.json#5`, `metrics.json#6`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert null\_rate\_high was raised. (`alert.json#1`)
4. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`lineage.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The source data itself failed its checks, and none of the changes retrieved explains it. | selected | The evidence states it directly. |  (`quality.json#1`, `metrics.json#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `quality.json#1` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- The source data itself failed its checks, and none of the changes retrieved explains it. (`quality.json#1`, `metrics.json#2`, `metrics.json#5`)
- depot\_worker received source data with missing or invalid values: check=not\_null(postcode), component=depot\_worker, timestamp=2027-03-04T13:09:00Z, status=FAILED, observed=0.41, expected=0.01 (`quality.json#1`, `metrics.json#2`, `metrics.json#5` and 1 more)
- The alert null\_rate\_high was raised. (`alert.json#1`)

**Concluded**

- depot\_worker received source data with missing or invalid values: check=not\_null(postcode), component=depot\_worker, timestamp=2027-03-04T13:09:00Z, status=FAILED, observed=0.41, expected=0.01. The source data itself failed its checks, and none of the changes retrieved explains it. (`quality.json#1`, `metrics.json#2`, `metrics.json#5` and 3 more)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`lineage.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Hold the affected input of depot\_worker aside, and ask its source for a corrected delivery.** (`quality.json#1`, `metrics.json#2`, `metrics.json#5`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Identify the affected load by its time and source.
2. Move it out of the publishing path, keeping the original.
3. Reload once a corrected delivery passes the same checks.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, medium: The step affects data or access, so keep the original until it is validated.
- Blast radius, low: 1 component(s) depend on depot\_worker. (`lineage.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`lineage.json#1`) |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`quality.json#1`)
- depot\_worker: postcode\_null\_rate went from 0.01 to 0.41. (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: Reports stop using the bad records but may be incomplete until reload.
- If not: Invalid values keep reaching reports.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`lineage.json#1`)

### Validation

Before:

- Confirm the failure is still happening: share of invalid values.
- Profile the failing column by source and by load time.
- Compare with the last load that passed.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| postcode\_null\_rate on depot\_worker | 0.41 | near 0.01, its level before the incident | at most 0.05 | above 0.05 | Derived from the retrieved samples. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- postcode\_null\_rate on depot\_worker is not at most 0.05
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Invalid values keep reaching reports.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | received source data with missing or invalid values |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The source data itself failed its checks, and none of the changes retrieved explains it. |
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
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`quality.json#1`, `metrics.json#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:lineage.json | unchanged | Same cause and grade. |
| file:metrics.json | weaker | Same cause, HIGH to MEDIUM. |
| file:quality.json | weaker | Same cause, HIGH to MEDIUM. |

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `quality.json`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (quality.json\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `lineage.json`. What does depot\_worker depend on? 1 record(s); 1 now cited (lineage.json\#1). Consistent with the explanation; no change to its grade.
4. Read `changes.json`. What set off the failure in depot\_worker? 1 record(s); none cited yet. Found what set off the failure.
5. Read `metrics.json`. Everything about the failure comes from one origin (file:quality.json). Does another agree? 6 record(s); 3 now cited (metrics.json\#2, metrics.json\#5, metrics.json\#6). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise, trigger seen by a second origin.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `60a1638bef70161a2989e52084da1d4a01ccf15b38195c6fd0097f503fc66687`
- Nothing was executed. Corroborix has no means of changing the investigated system.
