# Approval package: incident-01-6a3f5eada1, revision 1

**Package:** PKG-216D72AABD49  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.65)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV2 (the alert is marked high; requests or capacity are affected; 1 component(s) depend on it)  
**Failure domain:** Data pipeline failure  
**Decision:** PENDING

CHG-71 changed consumer.replicas on depot\_worker from 12 to 3. As a result, depot\_worker fell behind its input. Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:15:00Z (first) | depot\_worker | consumer\_group\_lag | backlog | 31000.0 | 190.0 | 285.0 | persistent |
| 2027-03-04T13:15:00Z | depot\_worker | consumers\_active | deviation | 3.0 | 12.0 | 6.0 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:11:00Z: CHG-71 changed consumer.replicas on depot\_worker from 12 to 3. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:11:00Z: Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. (`changes.json#1`, `metrics.json#8`)
3. **Mechanism.** 2027-03-04T13:15:00Z: depot\_worker fell behind its input: consumer\_group\_lag moved from 190 to 31000 (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`, `metrics.json#7`)
4. **Symptom.** 2027-03-04T13:34:00Z: The alert consumer\_group\_lag was raised. (`alert.json#1`)
5. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'consumer' can lead to this failure. |
| counterfactual | PASS | Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-71 changed consumer.replicas on depot\_worker from 12 to 3, and this caused it. | selected | Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. |  (`changes.json#1`, `metrics.json#8`) |  |
| H2 | CHG-321 changed log.retention\_days on route\_enricher from 7 to 14, and this caused it. | rejected | route\_enricher has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `metrics.json#1`) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-71 changed consumer.replicas on depot\_worker from 12 to 3. (`changes.json#1`)
- depot\_worker fell behind its input: consumer\_group\_lag moved from 190 to 31000 (`metrics.json#2`, `metrics.json#5`, `metrics.json#6` and 1 more)
- The alert consumer\_group\_lag was raised. (`alert.json#1`)

**Concluded**

- CHG-71 changed consumer.replicas on depot\_worker from 12 to 3. As a result, depot\_worker fell behind its input. Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. (`changes.json#1`, `metrics.json#8`, `metrics.json#2` and 3 more)
- A change to 'consumer' can lead to this failure. (`changes.json#1`)
- Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. (`changes.json#1`, `metrics.json#8`)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.
- The retrieved dependencies are complete.

**Not known**

- Request or input volume of depot\_worker
- a second origin that confirms the failure

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on route\_enricher from 7 to 14: route\_enricher has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set consumer.replicas on depot\_worker back from 3 to 12.** (`changes.json#1`, `metrics.json#8`)

- Setting: consumer.replicas on depot\_worker
- Now: 3
- Proposed: 12
- Basis: 12 is the value recorded before CHG-71.

1. Confirm consumer.replicas is still 3 on depot\_worker.
2. Change consumer.replicas to 12 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without file:changes.json, file:metrics.json. Check that source first.
- Reversibility, low: One recorded value changes, and 3 can be put back. (`changes.json#1`)
- Blast radius, low: 1 component(s) depend on depot\_worker. (`dependencies.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-71. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`dependencies.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 3 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: consumer\_group\_lag went from 190 to 31000. (`metrics.json#2`, `metrics.json#5`, `metrics.json#6`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: depot\_worker should stop failing this way: Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3.
- If not: Data gets later and may pass its retention period.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`dependencies.json#1`)

### Validation

Before:

- Confirm consumer.replicas is 3 now.
- Confirm the failure is still happening: backlog size.
- Compare arrival rate with processing rate.
- Check worker count and errors per message.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| backlog size | 400% of the limit | about 100% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| consumer\_group\_lag on depot\_worker | 31000 | near 190, its level before the incident | at most 285 | above 285 | Derived from the retrieved samples. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: consumer.replicas = 12. In force until CHG-71.

Roll back if any of these happens:

- backlog size is not below 85%
- consumer\_group\_lag on depot\_worker is not at most 285
- A downstream component starts to fail.

1. Set consumer.replicas on depot\_worker back to 3.
2. Confirm the running value is 3.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Data gets later and may pass its retention period.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 0 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | fell behind its input |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-71 changed consumer.replicas on depot\_worker from 12 to 3 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 12 (peak consumers\_active before the change) fits the old limit of 12 (100% used) but not the new limit of 3. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 8 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:11:00, first sign at 13:15:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 7 cited record(s) are. A clock may be wrong. (`changes.json#1`, `metrics.json#8` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:changes.json | abstains | The cause could no longer be established. |
| file:dependencies.json | unchanged | Same cause and grade. |
| file:metrics.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `metrics.json`. Did depot\_worker actually fail? 14 record(s); 4 now cited (metrics.json\#2, metrics.json\#5, metrics.json\#6). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `dependencies.json`. What does depot\_worker depend on? 1 record(s); 1 now cited (dependencies.json\#1). Consistent with the explanation; no change to its grade.
4. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `c24e3fb9aaf5702538a6fd84e56738e376051acb91bf10cc3df7057804647c41`
- Nothing was executed. Corroborix has no means of changing the investigated system.
