# Approval package: incident-04-b88f027db8, revision 1

**Package:** PKG-B6FB1A65CC47  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; 1 component(s) depend on it; runs are failing outright)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi. As a result, depot\_worker ran out of memory. Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:10:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:05:00Z: CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:05:00Z: Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. (`changes.json#2`, `metrics.json#3`)
3. **Mechanism.** 2027-03-04T13:08:00Z: depot\_worker ran out of memory: worker killed: OOMKilled, exit code 137 (`logs/worker.jsonl#1`, `runs.json#2`)
4. **Symptom.** 2027-03-04T13:12:00Z: The alert job\_failed was raised. (`alert.json#1`)
5. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'resources' can lead to this failure. |
| counterfactual | PASS | Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi, and this caused it. | selected | Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. |  (`changes.json#2`, `logs/worker.jsonl#1` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/worker.jsonl#1` and 1 more) |  (`changes.json#1`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi. (`changes.json#2`)
- depot\_worker ran out of memory: worker killed: OOMKilled, exit code 137 (`logs/worker.jsonl#1`, `runs.json#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi. As a result, depot\_worker ran out of memory. Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. (`changes.json#2`, `metrics.json#3`, `logs/worker.jsonl#1` and 3 more)
- A change to 'resources' can lead to this failure. (`changes.json#2`)
- Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. (`changes.json#2`, `metrics.json#3`)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of depot\_worker

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set resources.limits.memory on depot\_worker back from 2Gi to 4Gi.** (`changes.json#2`, `metrics.json#3`)

- Setting: resources.limits.memory on depot\_worker
- Now: 2Gi
- Proposed: 4Gi
- Basis: 4Gi is the value recorded before CHG-31.

1. Confirm resources.limits.memory is still 2Gi on depot\_worker.
2. Change resources.limits.memory to 4Gi through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 2Gi can be put back. (`changes.json#2`)
- Blast radius, low: 1 component(s) depend on depot\_worker. (`dependencies.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-31. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`dependencies.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 2Gi can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: depot\_worker should stop failing this way: Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB.
- If not: Workers are killed again whenever the same volume is processed.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`dependencies.json#1`)

### Validation

Before:

- Confirm resources.limits.memory is 2Gi now.
- Confirm the failure is still happening: memory utilisation.
- Compare peak memory with the configured limit before and after the first failure.
- Check whether input volume or batch size grew.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| memory utilisation | 144% of the limit | about 72% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: resources.limits.memory = 4Gi. In force until CHG-31.

Roll back if any of these happens:

- memory utilisation is not below 85%
- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set resources.limits.memory on depot\_worker back to 2Gi.
2. Confirm the running value is 2Gi.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Workers are killed again whenever the same volume is processed.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of memory |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-31 changed resources.limits.memory on depot\_worker from 4Gi to 2Gi |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 3.1 GB (peak memory\_working\_set\_bytes before the change) fits the old limit of 4.3 GB (72% used) but not the new limit of 2.1 GB. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:05:00, first sign at 13:08:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `metrics.json#3` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:dependencies.json | unchanged | Same cause and grade. |
| file:metrics.json | weaker | Same cause, HIGH to MEDIUM. |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/worker.jsonl`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/worker.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `metrics.json`. Would it have failed without this change? 6 record(s); 1 now cited (metrics.json\#3). Supports the explanation: failure would not have happened otherwise.
5. Read `runs.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin.
6. Read `dependencies.json`. What depends on the failing component? 1 record(s); 1 now cited (dependencies.json\#1). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `508fb12fe151bd7e57e674e9e7d7a005f62942a3fdb21b4d9facca48a15c9759`
- Nothing was executed. Corroborix has no means of changing the investigated system.
