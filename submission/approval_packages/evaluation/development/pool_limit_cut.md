# Approval package: incident-01-d8d68aab1b, revision 1

**Package:** PKG-1F60F152959A  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; requests or capacity are affected; 2 component(s) depend on it)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CHG-900 changed db.max\_connections on depot\_worker from 60 to 12. As a result, depot\_worker ran out of database connections. Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T12:59:00Z (first) | depot\_worker | db\_pool\_utilization | resource use | 1.0 | 0.285 | 0.4275 | persistent |
| 2027-03-04T12:59:00Z | depot\_worker | error\_rate | error rate | 0.45 | 0.01 | 0.015 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: CHG-900 changed db.max\_connections on depot\_worker from 60 to 12. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T12:59:00Z: Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. (`changes.json#2`, `metrics.json#5`)
3. **Mechanism.** 2027-03-04T12:59:00Z: depot\_worker ran out of database connections: connection pool waiters=6 pool\_max=12 (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4`, `metrics.json#2`, `metrics.json#5` and 1 more)
4. **Symptom.** 2027-03-04T12:59:00Z: depot\_worker: error\_rate moved from 0.01 to 0.45 (`metrics.json#9`, `metrics.json#12`, `metrics.json#13`)
5. **Symptom.** 2027-03-04T13:11:00Z: The alert error\_rate\_high was raised. (`alert.json#1`)
6. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest, route\_enricher. (`topology.json#1`, `topology.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 0 s before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'max\_conn' can lead to this failure. |
| counterfactual | PASS | Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-900 changed db.max\_connections on depot\_worker from 60 to 12, and this caused it. | selected | Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. |  (`changes.json#2`, `logs/app.jsonl#2` and 1 more) |  |
| H2 | CHG-456 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/app.jsonl#2` and 1 more) |  (`changes.json#1`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-900 changed db.max\_connections on depot\_worker from 60 to 12. (`changes.json#2`)
- depot\_worker ran out of database connections: connection pool waiters=6 pool\_max=12 (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4` and 3 more)
- depot\_worker: error\_rate moved from 0.01 to 0.45 (`metrics.json#9`, `metrics.json#12`, `metrics.json#13`)
- The alert error\_rate\_high was raised. (`alert.json#1`)

**Concluded**

- CHG-900 changed db.max\_connections on depot\_worker from 60 to 12. As a result, depot\_worker ran out of database connections. Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. (`changes.json#2`, `metrics.json#5`, `logs/app.jsonl#2` and 3 more)
- A change to 'max\_conn' can lead to this failure. (`changes.json#2`)
- Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. (`changes.json#2`, `metrics.json#5`)
- At risk downstream, with no failure observed yet: invoice\_ingest, route\_enricher. (`topology.json#1`, `topology.json#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of depot\_worker

## Changes that do not explain this failure

- CHG-456 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set db.max\_connections on depot\_worker back from 12 to 60.** (`changes.json#2`, `metrics.json#5`)

- Setting: db.max\_connections on depot\_worker
- Now: 12
- Proposed: 60
- Basis: 60 is the value recorded before CHG-900.

1. Confirm db.max\_connections is still 12 on depot\_worker.
2. Change db.max\_connections to 60 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 12 can be put back. (`changes.json#2`)
- Blast radius, medium: 2 component(s) depend on depot\_worker. (`topology.json#1`)
- Shared limit, medium: The database's own connection limit is not in the evidence. Check it before raising the pool.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | medium | medium | The database's own connection limit is not in the evidence. Check it before raising the pool. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 2 component(s) depend on depot\_worker. (`topology.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 12 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 3 failure record(s). (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4`)
- depot\_worker: db\_pool\_utilization went from 0.285 to 1. (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)
- depot\_worker: error\_rate went from 0.01 to 0.45. (`metrics.json#9`, `metrics.json#12`, `metrics.json#13`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses route\_enricher may see old, slow or missing results.
- If applied: depot\_worker should stop failing this way: Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12.
- If not: Requests keep queueing for a connection and time out.
- Components downstream: 2
- At risk: depot\_worker to invoice\_ingest (`topology.json#1`)
- At risk: depot\_worker to invoice\_ingest to route\_enricher (`topology.json#1`, `topology.json#2`)

### Validation

Before:

- Confirm db.max\_connections is 12 now.
- Confirm the failure is still happening: connection pool utilisation.
- Compare connections in use with the configured limit, per instance.
- List configuration changes to pool size, instance count and database limits.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| connection pool utilisation | 495% of the limit | about 99% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| error\_rate on depot\_worker | 0.45 | near 0.01, its level before the incident | at most 0.015 | above 0.015 | Derived from the retrieved samples. |
| the original error | 3 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: db.max\_connections = 60. In force until CHG-900.

Roll back if any of these happens:

- connection pool utilisation is not below 85%
- error\_rate on depot\_worker is not at most 0.015
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set db.max\_connections on depot\_worker back to 12.
2. Confirm the running value is 12.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Requests keep queueing for a connection and time out.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 3 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of database connections |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 4 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-900 changed db.max\_connections on depot\_worker from 60 to 12 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 59.4 (99% of the old limit of 60 was in use before the change) fits the old limit of 60 (99% used) but not the new limit of 12. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 13 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 12:59:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 11 cited record(s) are. A clock may be wrong. (`changes.json#2`, `metrics.json#5` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | weaker | Same cause, HIGH to MEDIUM. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:metrics.json | weaker | Same cause, HIGH to MEDIUM. |
| file:topology.json | unchanged | Same cause and grade. |

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/app.jsonl`. Did depot\_worker actually fail? 4 record(s), 3 showing failure; 3 now cited (logs/app.jsonl\#2, logs/app.jsonl\#3, logs/app.jsonl\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `metrics.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 14 record(s); 6 now cited (metrics.json\#5, metrics.json\#2, metrics.json\#6). Supports the explanation: mechanism seen by a second origin.
5. Read `topology.json`. Only one origin records the change. Did it really take effect? 2 record(s); 2 now cited (topology.json\#1, topology.json\#2). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `6733b0f16960defcd7ae01aaa552a2e577f58f30c86b813946affd8d06859e80`
- Nothing was executed. Corroborix has no means of changing the investigated system.
