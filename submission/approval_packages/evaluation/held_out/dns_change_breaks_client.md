# Approval package: incident-20-4166b7687c, revision 1

**Package:** PKG-872B00F9C9CB  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal. As a result, depot\_worker could not reach a service over the network. depot\_worker worked before the change. The failure names db-new.internal, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T13:06:00Z: NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:08:00Z: depot\_worker could not reach a service over the network: depot\_worker: could not resolve host db-new.internal: Name or service not known (`client.log#2`)
3. **Symptom.** 2027-03-04T13:09:00Z: The alert sync\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 2 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name db-new.internal. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names db-new.internal, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal, and this caused it. | selected | depot\_worker worked before the change. The failure names db-new.internal, which this change altered. |  (`changes.json#1`, `client.log#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `client.log#2` and 1 more) |  (`changes.json#2`) |

## What is known

**Observed**

- NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal. (`changes.json#1`)
- depot\_worker could not reach a service over the network: depot\_worker: could not resolve host db-new.internal: Name or service not known (`client.log#2`)
- The alert sync\_failed was raised. (`alert.json#1`)

**Concluded**

- NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal. As a result, depot\_worker could not reach a service over the network. depot\_worker worked before the change. The failure names db-new.internal, which this change altered. (`changes.json#1`, `client.log#2`, `alert.json#1`)
- The error and the change both name db-new.internal. (`changes.json#1`, `client.log#2`)
- depot\_worker worked before the change. The failure names db-new.internal, which this change altered. (`changes.json#1`, `client.log#1`, `client.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set db.host on depot\_worker back from db-new.internal to db-old.internal.** (`changes.json#1`, `client.log#1`, `client.log#2`)

- Setting: db.host on depot\_worker
- Now: db-new.internal
- Proposed: db-old.internal
- Basis: db-old.internal is the value recorded before NET-6.

1. Confirm db.host is still db-new.internal on depot\_worker.
2. Change db.host to db-old.internal through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and db-new.internal can be put back. (`changes.json#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before NET-6. (`changes.json#1`) |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`changes.json#1`) |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | db-new.internal can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`client.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: depot\_worker worked before the change. The failure names db-new.internal, which this change altered.
- If not: Calls to the unreachable service keep failing.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm db.host is db-new.internal now.
- Confirm the failure is still happening: connection failures.
- Test name resolution and the port from the same network.
- Review firewall and routing changes.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: db.host = db-old.internal. In force until NET-6.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set db.host on depot\_worker back to db-new.internal.
2. Confirm the running value is db-new.internal.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Calls to the unreachable service keep failing.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | could not reach a service over the network |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | NET-6 changed db.host on depot\_worker from db-old.internal to db-new.internal |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names db-new.internal, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:06:00, first sign at 13:08:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#1`, `client.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `client.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (client.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `dc7c29ccadd228cd32c42d0aff406982baa2671dab7d76040c2d507bf622ee2b`
- Nothing was executed. Corroborix has no means of changing the investigated system.
