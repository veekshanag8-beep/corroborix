# Approval package: incident-07-cd0d8d317c, revision 1

**Package:** PKG-A71991FEEA6D  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV3 (the alert is marked high; runs are failing outright)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s. As a result, depot\_worker gave up before normal work could finish. Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:10:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s. (`config_history.json#1`)
2. **Mechanism.** 2027-03-04T12:59:00Z: Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. (`config_history.json#1`, `job_history.json#1`)
3. **Mechanism.** 2027-03-04T13:10:00Z: depot\_worker gave up before normal work could finish: depot\_worker canceling statement due to statement timeout: timed out after 30s (`db.log#1`, `job_history.json#2`)
4. **Symptom.** 2027-03-04T13:11:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 11 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'timeout' can lead to this failure. |
| counterfactual | PASS | Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s, and this caused it. | selected | Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. |  (`config_history.json#1`, `db.log#1` and 1 more) |  |

## What is known

**Observed**

- cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s. (`config_history.json#1`)
- depot\_worker gave up before normal work could finish: depot\_worker canceling statement due to statement timeout: timed out after 30s (`db.log#1`, `job_history.json#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s. As a result, depot\_worker gave up before normal work could finish. Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. (`config_history.json#1`, `job_history.json#1`, `db.log#1` and 2 more)
- A change to 'timeout' can lead to this failure. (`config_history.json#1`)
- Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. (`config_history.json#1`, `job_history.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Recommendation

**Set statement\_timeout on depot\_worker back from 30s to 300s.** (`config_history.json#1`, `job_history.json#1`)

- Setting: statement\_timeout on depot\_worker
- Now: 30s
- Proposed: 300s
- Basis: 300s is the value recorded before cfg-8.

1. Confirm statement\_timeout is still 30s on depot\_worker.
2. Change statement\_timeout to 300s through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without file:config\_history.json, file:db.log. Check that source first.
- Reversibility, low: One recorded value changes, and 30s can be put back. (`config_history.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before cfg-8. (`config_history.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 30s can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`job_history.json#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s.
- If not: Healthy operations keep being cancelled.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm statement\_timeout is 30s now.
- Confirm the failure is still happening: operation duration against the timeout.
- Compare normal operation duration with the configured timeout.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: statement\_timeout = 300s. In force until cfg-8.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set statement\_timeout on depot\_worker back to 30s.
2. Confirm the running value is 30s.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Healthy operations keep being cancelled.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | gave up before normal work could finish |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | cfg-8 changed statement\_timeout on depot\_worker from 300s to 30s |
| failure would not have happened otherwise | 0.20 of 0.20 | Normal work takes up to 110 s. That fits the old timeout of 300 s but not the new one of 30 s. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:10:00. (`config_history.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`config_history.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`config_history.json#1`, `job_history.json#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:config\_history.json | abstains | The cause could no longer be established. |
| file:db.log | abstains | The cause could no longer be established. |
| file:job\_history.json | weaker | Same cause, HIGH to LOW. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `db.log`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (db.log\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `config\_history.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (config\_history.json\#1). Found what set off the failure.
4. Read `job\_history.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 2 now cited (job\_history.json\#1, job\_history.json\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `2ef54449c1545f034e6011b92628bb0a36d1c6ca39ffc8977e063fbd71ebfa3a`
- Nothing was executed. Corroborix has no means of changing the investigated system.
