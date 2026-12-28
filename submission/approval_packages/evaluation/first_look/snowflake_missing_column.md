# Approval package: incident-04-358e4a84ea, revision 1

**Package:** PKG-35BD46CFA1CE  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV3 (runs are failing outright)  
**Failure domain:** SQL or transformation error  
**Decision:** PENDING

PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier. As a result, invoice\_ingest ran a SQL statement the engine rejected. invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:25:00Z (first) | invoice\_ingest | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:04:00Z: PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:23:00Z: invoice\_ingest ran a SQL statement the engine rejected: level=error service=invoice\_ingest msg="SQL compilation error: invalid identifier 'CARRIER\_SCAC'" (`events.log#1`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:24:00Z: The alert refresh\_failed was raised. (`signal.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 19 min before the first failure. |
| place | PASS | depot\_worker feeds invoice\_ingest. |
| compatibility | PASS | The error and the change both name carrier\_scac. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier, and this caused it. | selected | invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered. |  (`changes.json#1`, `events.log#1` and 2 more) |  |

## What is known

**Observed**

- PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier. (`changes.json#1`)
- invoice\_ingest ran a SQL statement the engine rejected: level=error service=invoice\_ingest msg="SQL compilation error: invalid identifier 'CARRIER\_SCAC'" (`events.log#1`, `runs.json#2`)
- The alert refresh\_failed was raised. (`signal.json#1`)

**Concluded**

- PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier. As a result, invoice\_ingest ran a SQL statement the engine rejected. invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered. (`changes.json#1`, `events.log#1`, `runs.json#2` and 1 more)
- The error and the change both name carrier\_scac. (`changes.json#1`, `events.log#1`)
- invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered. (`changes.json#1`, `runs.json#1`, `events.log#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

## Recommendation

**Roll back PR-882 on depot\_worker.** (`changes.json#1`, `runs.json#1`, `events.log#1`)

- Basis: The earlier version is not in the evidence.

1. Review what PR-882 changed: Drop unused column carrier\_scac from dim\_carrier
2. Prepare a rollback through the normal release process.
3. Rerun invoice\_ingest on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before PR-882.

### Risk: high

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, high: Without invoice-ingest, a different cause would be named.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#1`)
- Blast radius, low: 0 component(s) depend on invoice\_ingest.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | low | 0 component(s) depend on invoice\_ingest. (`service_map.json#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`changes.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should work as it did before PR-882.
- If not: The output table is not refreshed.
- Components downstream: 0

### Validation

Before:

- Confirm the failure is still happening: failed queries.
- Validate the query with a dry run.
- Compare it with the last version that succeeded.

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

- Limit of this rollback: It brings the present fault back: The output table is not refreshed.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran a SQL statement the engine rejected |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | PR-882 on depot\_worker: Drop unused column carrier\_scac from dim\_carrier |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names carrier\_scac, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:04:00, first sign at 13:23:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker feeds invoice\_ingest. (`service_map.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#1`, `events.log#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:changes.json | abstains | The cause could no longer be established. |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |
| invoice-ingest | changes | A different answer would be given: invoice\_ingest is failing: run\_id=2, job=invoice\_ingest, started\_at=2027-03-04T13:22:00Z, ended\_at=2027-03-04T13:25:00Z, status=failed. PR-882 on depot\_worker:  |

## Investigation steps

1. Read `signal.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `events.log`. Did invoice\_ingest actually fail? 1 record(s), 1 showing failure; 1 now cited (events.log\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in invoice\_ingest? 1 record(s); none cited yet. Ruled out 1 other change(s).
4. Read `service\_map.json`. What does invoice\_ingest depend on? 1 record(s); none cited yet. Found what set off the failure.
5. Read `runs.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `fc57a01436697439258c2636cbd1de59d8510aed1bad86c1bc69a58c7497b3db`
- Nothing was executed. Corroborix has no means of changing the investigated system.
