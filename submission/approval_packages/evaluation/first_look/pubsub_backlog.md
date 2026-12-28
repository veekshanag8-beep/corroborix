# Approval package: incident-05-5ae3188a8d, revision 1

**Package:** PKG-B7E277C5460C  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.65)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high; requests or capacity are affected)  
**Failure domain:** Data pipeline failure  
**Decision:** PENDING

CHG-5 changed max\_workers on depot\_worker from 20 to 2. As a result, depot\_worker fell behind its input. Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:19:00Z (first) | depot\_worker | num\_undelivered\_messages | backlog | 51000.0 | 115.0 | 172.5 | persistent |
| 2027-03-04T13:19:00Z | depot\_worker | worker\_count | deviation | 2.0 | 20.0 | 10.0 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:14:00Z: CHG-5 changed max\_workers on depot\_worker from 20 to 2. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:14:00Z: Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. (`changes.json#1`, `monitoring/metrics.json#8`)
3. **Mechanism.** 2027-03-04T13:19:00Z: depot\_worker fell behind its input: num\_undelivered\_messages moved from 115 to 51000 (`monitoring/metrics.json#2`, `monitoring/metrics.json#5`, `monitoring/metrics.json#6`, `monitoring/metrics.json#7`)
4. **Symptom.** 2027-03-04T13:39:00Z: The alert num\_undelivered\_messages was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 5 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'max' can lead to this failure. |
| counterfactual | PASS | Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-5 changed max\_workers on depot\_worker from 20 to 2, and this caused it. | selected | Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. |  (`changes.json#1`, `monitoring/metrics.json#8`) |  |
| H2 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-5 changed max\_workers on depot\_worker from 20 to 2. (`changes.json#1`)
- depot\_worker fell behind its input: num\_undelivered\_messages moved from 115 to 51000 (`monitoring/metrics.json#2`, `monitoring/metrics.json#5`, `monitoring/metrics.json#6` and 1 more)
- The alert num\_undelivered\_messages was raised. (`alert.json#1`)

**Concluded**

- CHG-5 changed max\_workers on depot\_worker from 20 to 2. As a result, depot\_worker fell behind its input. Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. (`changes.json#1`, `monitoring/metrics.json#8`, `monitoring/metrics.json#2` and 3 more)
- A change to 'max' can lead to this failure. (`changes.json#1`)
- Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. (`changes.json#1`, `monitoring/metrics.json#8`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.

**Not known**

- Request or input volume of depot\_worker
- a second origin that confirms the failure
- a dependency map

## Recommendation

**Set max\_workers on depot\_worker back from 2 to 20.** (`changes.json#1`, `monitoring/metrics.json#8`)

- Setting: max\_workers on depot\_worker
- Now: 2
- Proposed: 20
- Basis: 20 is the value recorded before CHG-5.

1. Confirm max\_workers is still 2 on depot\_worker.
2. Change max\_workers to 20 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without file:changes.json, file:monitoring/metrics.json. Check that source first.
- Reversibility, low: One recorded value changes, and 2 can be put back. (`changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-5. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 2 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: num\_undelivered\_messages went from 115 to 51000. (`monitoring/metrics.json#2`, `monitoring/metrics.json#5`, `monitoring/metrics.json#6`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2.
- If not: Data gets later and may pass its retention period.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm max\_workers is 2 now.
- Confirm the failure is still happening: backlog size.
- Compare arrival rate with processing rate.
- Check worker count and errors per message.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| backlog size | 1000% of the limit | about 100% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| num\_undelivered\_messages on depot\_worker | 51000 | near 115, its level before the incident | at most 172 | above 172 | Derived from the retrieved samples. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: max\_workers = 20. In force until CHG-5.

Roll back if any of these happens:

- backlog size is not below 85%
- num\_undelivered\_messages on depot\_worker is not at most 172
- A downstream component starts to fail.

1. Set max\_workers on depot\_worker back to 2.
2. Confirm the running value is 2.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Data gets later and may pass its retention period.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 0 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | fell behind its input |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-5 changed max\_workers on depot\_worker from 20 to 2 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 20 (peak worker\_count before the change) fits the old limit of 20 (100% used) but not the new limit of 2. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 7 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:14:00, first sign at 13:19:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 7 cited record(s) are. A clock may be wrong. (`changes.json#1`, `monitoring/metrics.json#8` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:changes.json | abstains | The cause could no longer be established. |
| file:monitoring/metrics.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `monitoring/metrics.json`. Did depot\_worker actually fail? 14 record(s); 4 now cited (monitoring/metrics.json\#2, monitoring/metrics.json\#5, monitoring/metrics.json\#6). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `1df5d5362c81028f11840d8da6713a39cf75a932c8993c2566428ae087bac4d4`
- Nothing was executed. Corroborix has no means of changing the investigated system.
