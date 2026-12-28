# Approval package: incident-03-b5ea367e0d, revision 1

**Package:** PKG-6BD95CCC3CBE  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3. As a result, depot\_worker was given a configuration value it could not use. depot\_worker worked before the change. The failure names scans-v3, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3. (`config_changes.json#1`)
2. **Mechanism.** 2027-03-04T13:02:00Z: depot\_worker was given a configuration value it could not use: depot\_worker: UnknownTopicOrPartition: topic scans-v3 does not exist (`app.log#2`)
3. **Symptom.** 2027-03-04T13:03:00Z: The alert publish\_errors was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name scans-v3. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names scans-v3, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3, and this caused it. | selected | depot\_worker worked before the change. The failure names scans-v3, which this change altered. |  (`config_changes.json#1`, `app.log#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`config_changes.json#2`, `app.log#2` and 1 more) |  (`config_changes.json#2`) |

## What is known

**Observed**

- CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3. (`config_changes.json#1`)
- depot\_worker was given a configuration value it could not use: depot\_worker: UnknownTopicOrPartition: topic scans-v3 does not exist (`app.log#2`)
- The alert publish\_errors was raised. (`alert.json#1`)

**Concluded**

- CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3. As a result, depot\_worker was given a configuration value it could not use. depot\_worker worked before the change. The failure names scans-v3, which this change altered. (`config_changes.json#1`, `app.log#2`, `alert.json#1`)
- The error and the change both name scans-v3. (`config_changes.json#1`, `app.log#2`)
- depot\_worker worked before the change. The failure names scans-v3, which this change altered. (`config_changes.json#1`, `app.log#1`, `app.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`config_changes.json#2`)

## Recommendation

**Set kafka.topic on depot\_worker back from scans-v3 to scans-v2.** (`config_changes.json#1`, `app.log#1`, `app.log#2`)

- Setting: kafka.topic on depot\_worker
- Now: scans-v3
- Proposed: scans-v2
- Basis: scans-v2 is the value recorded before CFG-31.

1. Confirm kafka.topic is still scans-v3 on depot\_worker.
2. Change kafka.topic to scans-v2 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:config\_changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and scans-v3 can be put back. (`config_changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CFG-31. (`config_changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | scans-v3 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`app.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: depot\_worker worked before the change. The failure names scans-v3, which this change altered.
- If not: The component keeps failing at the same step.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm kafka.topic is scans-v3 now.
- Confirm the failure is still happening: successful starts and runs.
- Compare the running configuration with the last version that worked.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: kafka.topic = scans-v2. In force until CFG-31.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set kafka.topic on depot\_worker back to scans-v3.
2. Confirm the running value is scans-v3.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: The component keeps failing at the same step.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | was given a configuration value it could not use |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CFG-31 changed kafka.topic on depot\_worker from scans-v2 to scans-v3 |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names scans-v3, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:02:00. (`config_changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`config_changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`config_changes.json#1`, `app.log#2` and 2 more)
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

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `config\_changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (config\_changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `7c768efcec6476efd2f14efbedc15349d1ee2467dc0b976e70cc5a1c053725dd`
- Nothing was executed. Corroborix has no means of changing the investigated system.
