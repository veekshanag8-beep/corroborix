# Approval package: incident-12-0f3e90eea0, revision 1

**Package:** PKG-2BC18E6509D9  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; requests or capacity are affected; runs are failing outright)  
**Failure domain:** Cloud service degradation or misconfiguration  
**Decision:** PENDING

depot\_worker depended on a degraded cloud service: BigQuery job failed: backendError 503, please retry. The provider's own errors or status notice show the service was degraded.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:07:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:05:00Z: The provider's own errors or status notice show the service was degraded. (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2`)
2. **Mechanism.** 2027-03-04T13:05:00Z: depot\_worker depended on a degraded cloud service: BigQuery job failed: backendError 503, please retry (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert query\_errors was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The provider's own errors or status notice show the service was degraded. | selected | The evidence states it directly. |  (`logs/query.jsonl#1`, `logs/query.jsonl#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/query.jsonl#1` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- The provider's own errors or status notice show the service was degraded. (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2`)
- depot\_worker depended on a degraded cloud service: BigQuery job failed: backendError 503, please retry (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2`)
- The alert query\_errors was raised. (`alert.json#1`)

**Concluded**

- depot\_worker depended on a degraded cloud service: BigQuery job failed: backendError 503, please retry. The provider's own errors or status notice show the service was degraded. (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2` and 1 more)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Pause retries for depot\_worker until the provider recovers, then rerun the failed work.** (`logs/query.jsonl#1`, `logs/query.jsonl#2`, `runs.json#2`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Confirm the provider's status for this service and region.
2. Pause or slow automatic retries.
3. Rerun failed work in order after recovery.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, low: No configuration or code changes.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | low | low | No configuration or code changes. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | Only work that failed is repeated. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | low | medium | Nothing needs undoing. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: Work is delayed but not lost.
- If not: Jobs that use this service keep failing until it recovers.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: cloud API error rate.
- Check the provider status page for the same service and region.
- Compare error rates across regions and projects.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 3 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: Nothing is changed, so nothing has to be restored.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Stop the rerun.
2. Keep the last good output in use.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.


## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 3 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | depended on a degraded cloud service |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 4 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The provider's own errors or status notice show the service was degraded. |
| failure would not have happened otherwise | 0.15 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.05 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`logs/query.jsonl#1`, `logs/query.jsonl#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | weaker | Same cause, HIGH to MEDIUM. |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/query.jsonl`. Did depot\_worker actually fail? 2 record(s), 2 showing failure; 2 now cited (logs/query.jsonl\#1, logs/query.jsonl\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `runs.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise, trigger seen by a second origin.
4. Read `changes.json`. Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Ruled out 1 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `810c83ea137a1558940cf12bf3faaf4bd1ea76e2b9411d3e29f812a354a876ca`
- Nothing was executed. Corroborix has no means of changing the investigated system.
