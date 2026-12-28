# Approval package: incident-08-e4c482dd9a, revision 1

**Package:** PKG-5A048485C245  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV3 (the alert is marked high; reported data may be wrong or missing)  
**Failure domain:** Data quality or unexpected source data  
**Decision:** PENDING

invoice\_ingest received source data with missing or invalid values: Expectation failed: values in column fx\_rate must be between 0.001 and 1000; 312 rows out of range. The source data itself failed its checks, and none of the changes retrieved explains it.

## Causal chain

1. **Trigger.** 2027-03-04T13:27:00Z: The source data itself failed its checks, and none of the changes retrieved explains it. (`incident.json/logs#1`, `incident.json/data_quality#1`)
2. **Mechanism.** 2027-03-04T13:27:00Z: invoice\_ingest received source data with missing or invalid values: Expectation failed: values in column fx\_rate must be between 0.001 and 1000; 312 rows out of range (`incident.json/logs#1`, `incident.json/data_quality#1`)
3. **Symptom.** 2027-03-04T13:29:00Z: The alert dq\_failure was raised. (`incident.json/alert#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The source data itself failed its checks, and none of the changes retrieved explains it. | selected | The evidence states it directly. |  (`incident.json/logs#1`, `incident.json/data_quality#1`) |  |

## What is known

**Observed**

- The source data itself failed its checks, and none of the changes retrieved explains it. (`incident.json/logs#1`, `incident.json/data_quality#1`)
- invoice\_ingest received source data with missing or invalid values: Expectation failed: values in column fx\_rate must be between 0.001 and 1000; 312 rows out of range (`incident.json/logs#1`, `incident.json/data_quality#1`)
- The alert dq\_failure was raised. (`incident.json/alert#1`)

**Concluded**

- invoice\_ingest received source data with missing or invalid values: Expectation failed: values in column fx\_rate must be between 0.001 and 1000; 312 rows out of range. The source data itself failed its checks, and none of the changes retrieved explains it. (`incident.json/logs#1`, `incident.json/data_quality#1`, `incident.json/alert#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Recommendation

**Hold the affected input of invoice\_ingest aside, and ask its source for a corrected delivery.** (`incident.json/logs#1`, `incident.json/data_quality#1`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Identify the affected load by its time and source.
2. Move it out of the publishing path, keeping the original.
3. Reload once a corrected delivery passes the same checks.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, low: No single origin decides the answer.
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

- invoice\_ingest: 2 failure record(s). (`incident.json/logs#1`, `incident.json/data_quality#1`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: Reports stop using the bad records but may be incomplete until reload.
- If not: Invalid values keep reaching reports.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: share of invalid values.
- Profile the failing column by source and by load time.
- Compare with the last load that passed.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 2 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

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

- Limit of this rollback: It brings the present fault back: Invalid values keep reaching reports.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 2 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | received source data with missing or invalid values |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The source data itself failed its checks, and none of the changes retrieved explains it. |
| failure would not have happened otherwise | 0.15 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.05 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 3 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 3 cited record(s) are. A clock may be wrong. (`incident.json/logs#1`, `incident.json/data_quality#1` and 1 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:incident.json/data\_quality | weaker | Same cause, HIGH to MEDIUM. |
| invoice-ingest | weaker | Same cause, HIGH to MEDIUM. |

## Missing evidence

- a dependency map

## Similar past notes (context only)

- Vendor sent rates multiplied by 10000 (`incident.json/past_incidents#1`)

## Investigation steps

1. Read `incident.json/alert`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `incident.json/logs`. Did invoice\_ingest actually fail? 1 record(s), 1 showing failure; 1 now cited (incident.json/logs\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `incident.json/changes`. What set off the failure in invoice\_ingest? 1 record(s); none cited yet. Found what set off the failure.
4. Read `incident.json/data\_quality`. Everything about the failure comes from one origin (invoice-ingest). Does another agree? 1 record(s), 1 showing failure; 1 now cited (incident.json/data\_quality\#1). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise, trigger seen by a second origin.
5. Read `incident.json/past\_incidents`. Has this happened before? (Context for the reviewer, never proof.) 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `b0dd94307eba5cb44a2a4dbda90efeeecda0a191ecf46610ab66724c3d6fd1d0`
- Nothing was executed. Corroborix has no means of changing the investigated system.
