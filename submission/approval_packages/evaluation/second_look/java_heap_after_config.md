# Approval package: incident-02-5214451eb0, revision 1

**Package:** PKG-362D4FB247D7  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.75)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024. As a result, depot\_worker ran out of memory. jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it.

## Causal chain

1. **Trigger.** 2027-03-04T13:23:00Z: OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:26:00Z: depot\_worker ran out of memory: depot\_worker: java.lang.OutOfMemoryError: Java heap space (`service.log#2`, `service.log#3`)
3. **Symptom.** 2027-03-04T13:32:00Z: The alert pod\_restarts was raised. (`alerts.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'heap' can lead to this failure. |
| counterfactual | SUPPORTED | jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024, and this caused it. | selected | jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |  (`changes.json#1`, `service.log#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `service.log#2` and 1 more) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024. (`changes.json#1`)
- depot\_worker ran out of memory: depot\_worker: java.lang.OutOfMemoryError: Java heap space (`service.log#2`, `service.log#3`)
- The alert pod\_restarts was raised. (`alerts.json#1`)

**Concluded**

- OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024. As a result, depot\_worker ran out of memory. jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. (`changes.json#1`, `service.log#2`, `service.log#3` and 1 more)
- A change to 'heap' can lead to this failure. (`changes.json#1`)
- jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. (`changes.json#1`, `service.log#1`, `service.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set jvm.max\_heap\_mb on depot\_worker back from 1024 to 8192.** (`changes.json#1`, `service.log#1`, `service.log#2`)

- Setting: jvm.max\_heap\_mb on depot\_worker
- Now: 1024
- Proposed: 8192
- Basis: 8192 is the value recorded before OPS-3.

1. Confirm jvm.max\_heap\_mb is still 1024 on depot\_worker.
2. Change jvm.max\_heap\_mb to 8192 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 1024 can be put back. (`changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before OPS-3. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 1024 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 2 failure record(s). (`service.log#2`, `service.log#3`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it.
- If not: Workers are killed again whenever the same volume is processed.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm jvm.max\_heap\_mb is 1024 now.
- Confirm the failure is still happening: memory utilisation.
- Compare peak memory with the configured limit before and after the first failure.
- Check whether input volume or batch size grew.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 2 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: jvm.max\_heap\_mb = 8192. In force until OPS-3.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set jvm.max\_heap\_mb on depot\_worker back to 1024.
2. Confirm the running value is 1024.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Workers are killed again whenever the same volume is processed.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 2 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of memory |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | OPS-3 changed jvm.max\_heap\_mb on depot\_worker from 8192 to 1024 |
| failure would not have happened otherwise | 0.10 of 0.20 | jvm.max\_heap\_mb fell from 8192 to 1024, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:23:00, first sign at 13:26:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#1`, `service.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alerts.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `service.log`. Did depot\_worker actually fail? 3 record(s), 2 showing failure; 2 now cited (service.log\#2, service.log\#3). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `41ce3aa76fa50bbcd542f31c48bbe9abf86a499034a9919d01397f9970387c3a`
- Nothing was executed. Corroborix has no means of changing the investigated system.
