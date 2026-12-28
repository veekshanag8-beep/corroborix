# Approval package: incident-04-7a6512fd08, revision 1

**Package:** PKG-0C0A2512EB6C  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high; reported data may be wrong or missing)  
**Failure domain:** Data quality or unexpected source data  
**Decision:** PENDING

DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone. As a result, depot\_worker loaded duplicate records. depot\_worker worked before the change and failed after it.

## Causal chain

1. **Trigger.** 2027-03-04T13:09:00Z: DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone. (`deployments.json#1`)
2. **Mechanism.** 2027-03-04T13:18:00Z: depot\_worker loaded duplicate records: depot\_worker: duplicate rows detected: 48210 duplicate values for key shipment\_id (`quality.log#2`)
3. **Symptom.** 2027-03-04T13:19:00Z: The alert quality\_check\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 9 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'join' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`deployments.json#1`, `quality.log#2` and 1 more) |  |

## What is known

**Observed**

- DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone. (`deployments.json#1`)
- depot\_worker loaded duplicate records: depot\_worker: duplicate rows detected: 48210 duplicate values for key shipment\_id (`quality.log#2`)
- The alert quality\_check\_failed was raised. (`alert.json#1`)

**Concluded**

- DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone. As a result, depot\_worker loaded duplicate records. depot\_worker worked before the change and failed after it. (`deployments.json#1`, `quality.log#2`, `alert.json#1`)
- A change to 'join' can lead to this failure. (`deployments.json#1`)
- depot\_worker worked before the change and failed after it. (`deployments.json#1`, `quality.log#1`, `quality.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Recommendation

**Roll back DEP-14 on depot\_worker to JOIN tariffs t ON s.zone = t.zone AND s.day = t.day.** (`deployments.json#1`, `quality.log#1`, `quality.log#2`)

- Setting: model.sql on depot\_worker
- Now: JOIN tariffs t ON s.zone = t.zone
- Proposed: JOIN tariffs t ON s.zone = t.zone AND s.day = t.day
- Basis: Recorded in the change.

1. Review what DEP-14 changed: Rewrite tariff join in model
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:deployments.json. Check that source first.
- Reversibility, low: One recorded value changes, and JOIN tariffs t ON s.zone = t.zone can be put back. (`deployments.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | medium | high | The step moves, reshapes or expires data. Keep the original until the result is checked. |
| Performance | low | medium | The value was in use before DEP-14. (`deployments.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | JOIN tariffs t ON s.zone = t.zone can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`quality.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before DEP-14.
- If not: Totals stay overstated.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm model.sql is JOIN tariffs t ON s.zone = t.zone now.
- Confirm the failure is still happening: duplicate rate.
- Count duplicates by key and load.
- Check for a retried or replayed load.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: model.sql = JOIN tariffs t ON s.zone = t.zone AND s.day = t.day. In force until DEP-14.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set model.sql on depot\_worker back to JOIN tariffs t ON s.zone = t.zone.
2. Confirm the running value is JOIN tariffs t ON s.zone = t.zone.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Totals stay overstated.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | loaded duplicate records |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | DEP-14 changed model.sql on depot\_worker from JOIN tariffs t ON s.zone = t.zone AND s.day = t.day to JOIN tariffs t ON s.zone = t.zone |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:09:00, first sign at 13:18:00. (`deployments.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`deployments.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`deployments.json#1`, `quality.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:deployments.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `quality.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (quality.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `deployments.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (deployments.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `bdff6b68328c74d9601fa2d135a8bf13a7bf850628e66e0da221f6ab4232be69`
- Nothing was executed. Corroborix has no means of changing the investigated system.
