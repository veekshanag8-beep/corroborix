# Approval package: incident-02-6628c17232, revision 1

**Package:** PKG-DFA0EC2217A4  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** LOW (0.45)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV4 (no wider effect was observed)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g. As a result, depot\_worker ran out of memory. Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB.

## Causal chain

1. **Trigger.** 2027-03-04T13:09:00Z: tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g. (`config_changes.json#1`)
2. **Mechanism.** 2027-03-04T13:09:00Z: Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. (`config_changes.json#1`, `spark-driver.log#2`)
3. **Mechanism.** 2027-03-04T13:19:00Z: depot\_worker ran out of memory: 13:19:00,431 ERROR \[depot\_worker\] ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by YARN for exceeding memory limits. 5.6 GB of... (`spark-driver.log#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 10 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'executor' can lead to this failure. |
| counterfactual | PASS | Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g, and this caused it. | selected | Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. |  (`config_changes.json#1`, `spark-driver.log#2`) |  |
| H2 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g. (`config_changes.json#1`)
- depot\_worker ran out of memory: 13:19:00,431 ERROR \[depot\_worker\] ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by YARN for exceeding memory limits. 5.6 GB of... (`spark-driver.log#2`)

**Concluded**

- tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g. As a result, depot\_worker ran out of memory. Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. (`config_changes.json#1`, `spark-driver.log#2`)
- A change to 'executor' can lead to this failure. (`config_changes.json#1`)
- Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. (`config_changes.json#1`, `spark-driver.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- a second origin that confirms the failure
- a dependency map

## Recommendation

**Set spark.executor.memory on depot\_worker back from 5g to 10g.** (`config_changes.json#1`, `spark-driver.log#2`)

- Setting: spark.executor.memory on depot\_worker
- Now: 5g
- Proposed: 10g
- Basis: 10g is the value recorded before tf-331.

1. Confirm spark.executor.memory is still 5g on depot\_worker.
2. Change spark.executor.memory to 10g through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:config\_changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 5g can be put back. (`config_changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before tf-331. (`config_changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 5g can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`spark-driver.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB.
- If not: Workers are killed again whenever the same volume is processed.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm spark.executor.memory is 5g now.
- Confirm the failure is still happening: memory utilisation.
- Compare peak memory with the configured limit before and after the first failure.
- Check whether input volume or batch size grew.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| memory utilisation | 112% of the limit | about 56% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: spark.executor.memory = 10g. In force until tf-331.

Roll back if any of these happens:

- memory utilisation is not below 85%
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set spark.executor.memory on depot\_worker back to 5g.
2. Confirm the running value is 5g.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Workers are killed again whenever the same volume is processed.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of memory |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | tf-331 changed spark.executor.memory on depot\_worker from 10g to 5g |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 5.6 GB (5.6 GB in use when it failed) fits the old limit of 10 GB (56% used) but not the new limit of 5 GB. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 2 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:09:00, first sign at 13:19:00. (`config_changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`config_changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`config_changes.json#1`, `spark-driver.log#2`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:config\_changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alerts.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `spark-driver.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (spark-driver.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `config\_changes.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (config\_changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: 1 email
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `487283ddd2f8d145b3cdf2d83db54b270240211f147f2454b9f54fccec4d672b`
- Nothing was executed. Corroborix has no means of changing the investigated system.
