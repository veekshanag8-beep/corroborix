# Approval package: incident-02-ba832f5eaa, revision 1

**Package:** PKG-DBD65E0C9E52  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Data pipeline failure  
**Decision:** PENDING

CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \*. As a result, invoice\_ingest ran without upstream data that had not arrived. invoice\_ingest worked before the change and failed after it.

## Causal chain

1. **Trigger.** 2027-03-04T13:14:00Z: CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \*. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:29:00Z: invoice\_ingest ran without upstream data that had not arrived: invoice\_ingest: upstream partition for today not found, depot\_worker has not finished (`scheduler.log#2`)
3. **Symptom.** 2027-03-04T13:30:00Z: The alert run\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 15 min before the first failure. |
| place | PASS | The change was made to invoice\_ingest itself. |
| compatibility | PASS | A change to 'schedule' can lead to this failure. |
| counterfactual | SUPPORTED | invoice\_ingest worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \*, and this caused it. | selected | invoice\_ingest worked before the change and failed after it. |  (`changes.json#1`, `scheduler.log#2` and 1 more) |  |
| H2 | depot\_worker failed first and passed the problem on to invoice\_ingest. | unresolved | Nothing retrieved shows how depot\_worker was doing at the time. Missing: Runs, logs or traces of depot\_worker from when it began. |  |  |

## What is known

**Observed**

- CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \*. (`changes.json#1`)
- invoice\_ingest ran without upstream data that had not arrived: invoice\_ingest: upstream partition for today not found, depot\_worker has not finished (`scheduler.log#2`)
- The alert run\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \*. As a result, invoice\_ingest ran without upstream data that had not arrived. invoice\_ingest worked before the change and failed after it. (`changes.json#1`, `scheduler.log#2`, `alert.json#1`)
- A change to 'schedule' can lead to this failure. (`changes.json#1`)
- invoice\_ingest worked before the change and failed after it. (`changes.json#1`, `scheduler.log#1`, `scheduler.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- Runs, logs or traces of depot\_worker from when it began
- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Recommendation

**Set schedule.cron on invoice\_ingest back from 0 5 \* \* \* to 0 7 \* \* \*.** (`changes.json#1`, `scheduler.log#1`, `scheduler.log#2`)

- Setting: schedule.cron on invoice\_ingest
- Now: 0 5 \* \* \*
- Proposed: 0 7 \* \* \*
- Basis: 0 7 \* \* \* is the value recorded before CHG-601.

1. Confirm schedule.cron is still 0 5 \* \* \* on invoice\_ingest.
2. Change schedule.cron to 0 7 \* \* \* through the normal release process.
3. Check that invoice\_ingest has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without file:changes.json, invoice-ingest. Check that source first.
- Reversibility, low: One recorded value changes, and 0 5 \* \* \* can be put back. (`changes.json#1`)
- Blast radius, low: 0 component(s) depend on invoice\_ingest.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-601. (`changes.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | low | 0 component(s) depend on invoice\_ingest. (`dependencies.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 0 5 \* \* \* can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`scheduler.log#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should stop failing this way: invoice\_ingest worked before the change and failed after it.
- If not: Consumers keep reading old or partial data.
- Components downstream: 0

### Validation

Before:

- Confirm schedule.cron is 0 5 \* \* \* now.
- Confirm the failure is still happening: data freshness.
- Compare the arrival time of the input with its schedule.
- Check the producing job's last run.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: schedule.cron = 0 7 \* \* \*. In force until CHG-601.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set schedule.cron on invoice\_ingest back to 0 5 \* \* \*.
2. Confirm the running value is 0 5 \* \* \*.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Consumers keep reading old or partial data.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran without upstream data that had not arrived |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-601 changed schedule.cron on invoice\_ingest from 0 7 \* \* \* to 0 5 \* \* \* |
| failure would not have happened otherwise | 0.10 of 0.20 | invoice\_ingest worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:14:00, first sign at 13:29:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. invoice\_ingest is invoice\_ingest itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#1`, `scheduler.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| file:changes.json | abstains | The cause could no longer be established. |
| invoice-ingest | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `scheduler.log`. Did invoice\_ingest actually fail? 2 record(s), 1 showing failure; 1 now cited (scheduler.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `dependencies.json`. What does invoice\_ingest depend on? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
4. Read `changes.json`. What set off the failure in invoice\_ingest? 1 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `27d0697f8a81a7aa3253d924a76c016fb3a17271e24333188c6d42691968d376`
- Nothing was executed. Corroborix has no means of changing the investigated system.
