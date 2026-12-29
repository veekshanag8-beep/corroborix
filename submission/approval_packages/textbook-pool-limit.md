# Approval package: mvp-incident-64800bc915, revision 1

**Package:** PKG-63FBB3CB5372  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (1.00)  
**Severity:** SEV3 (requests or capacity are affected)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

chg-1042 changed database.max\_connections on orders-api from 50 to 10. As a result, orders-api ran out of database connections. Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2026-01-15T09:08:00Z (first) | orders-api | http\_5xx\_rate | error rate | 0.18 | 0.0045 | 0.0095 | persistent |
| 2026-01-15T09:08:00Z | orders-api | request\_latency\_p95\_ms | latency | 1450.0 | 177.5 | 266.25 | persistent |
| 2026-01-15T09:08:00Z | orders-api | db\_connection\_pool\_utilization | resource use | 0.97 | 0.335 | 0.5025 | persistent |

## Causal chain

1. **Trigger.** 2026-01-15T09:06:00Z: chg-1042 changed database.max\_connections on orders-api from 50 to 10. (`changes.json#2`, `logs/events.log#3`, `config/app.yaml#4`)
2. **Mechanism.** 2026-01-15T09:06:00Z: Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. (`changes.json#2`, `logs/events.log#4`)
3. **Mechanism.** 2026-01-15T09:07:00Z: orders-api ran out of database connections: orders-api instance=orders-api-1 "connection acquisition timed out after 3000ms pool\_utilization=0.94" (`logs/events.log#4`, `logs/events.log#5`, `logs/events.log#6`, `logs/events.log#7`, `logs/events.log#8` and 1 more)
4. **Symptom.** 2026-01-15T09:08:00Z: orders-api: http\_5xx\_rate moved from 0.0045 to 0.18 (`metrics.json#2`, `metrics.json#3`, `metrics.json#4`)
5. **Symptom.** 2026-01-15T09:08:00Z: orders-api: request\_latency\_p95\_ms moved from 177.5 to 1450 (`metrics.json#8`, `metrics.json#9`, `metrics.json#10`)
6. **Symptom.** 2026-01-15T09:12:00Z: The alert http\_5xx\_rate was raised. (`signals.json#1`)
7. **Symptom.** 2026-01-15T09:12:10Z: The alert request\_latency\_p95\_ms was raised. (`signals.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 60 s before the first failure. |
| place | PASS | The change was made to orders-api itself. |
| compatibility | PASS | A change to 'max\_conn' can lead to this failure. The failure reports the new limit of 10, and orders-api worked under 50. |
| counterfactual | PASS | Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | chg-1042 changed database.max\_connections on orders-api from 50 to 10, and this caused it. | selected | Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. |  (`changes.json#2`, `logs/events.log#4`) |  |
| H2 | chg-1039 changed retry.max\_attempts on notifications-worker from 3 to 5, and this caused it. | rejected | notifications-worker has no known link to orders-api. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `logs/events.log#4`) |  (`changes.json#1`) |
| H3 | orders-api received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of orders-api. |  |  |

## What is known

**Observed**

- chg-1042 changed database.max\_connections on orders-api from 50 to 10. (`changes.json#2`, `logs/events.log#3`, `config/app.yaml#4`)
- orders-api ran out of database connections: orders-api instance=orders-api-1 "connection acquisition timed out after 3000ms pool\_utilization=0.94" (`logs/events.log#4`, `logs/events.log#5`, `logs/events.log#6` and 3 more)
- orders-api: http\_5xx\_rate moved from 0.0045 to 0.18 (`metrics.json#2`, `metrics.json#3`, `metrics.json#4`)
- orders-api: request\_latency\_p95\_ms moved from 177.5 to 1450 (`metrics.json#8`, `metrics.json#9`, `metrics.json#10`)
- The alert http\_5xx\_rate was raised. (`signals.json#1`)
- The alert request\_latency\_p95\_ms was raised. (`signals.json#2`)

**Concluded**

- chg-1042 changed database.max\_connections on orders-api from 50 to 10. As a result, orders-api ran out of database connections. Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. (`changes.json#2`, `logs/events.log#3`, `config/app.yaml#4` and 3 more)
- A change to 'max\_conn' can lead to this failure. The failure reports the new limit of 10, and orders-api worked under 50. (`changes.json#2`, `logs/events.log#4`)
- Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. (`changes.json#2`, `logs/events.log#4`)

**Taken for granted**

- Clocks of different sources agree to within 5 minutes. A smaller gap between two sources does not prove an order.
- The earlier readings show normal behaviour. No longer history was retrieved.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of orders-api
- a dependency map

## Changes that do not explain this failure

- chg-1039 changed retry.max\_attempts on notifications-worker from 3 to 5: notifications-worker has no known link to orders-api.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set database.max\_connections on orders-api back from 10 to 50.** (`changes.json#2`, `logs/events.log#4`, `logs/events.log#3`, `config/app.yaml#4`)

- Setting: database.max\_connections on orders-api
- Now: 10
- Proposed: 50
- Basis: 50 is the value recorded before chg-1042.

1. Confirm database.max\_connections is still 10 on orders-api.
2. Change database.max\_connections to 50 through the normal release process.
3. Check that orders-api has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (1.00).
- Diagnosis stability, medium: The cause cannot be established without change-tracker. Check that source first.
- Reversibility, low: One recorded value changes, and 10 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.
- Shared limit, low: 2 instance(s) x 50 = 100, against a limit of 200 on orders-db. (`logs/events.log#10`, `config/app.yaml#2`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | 2 instance(s) x 50 = 100, against a limit of 200 on orders-db. (`logs/events.log#10`, `config/app.yaml#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 10 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- orders-api: 5 failure record(s). (`logs/events.log#4`, `logs/events.log#5`, `logs/events.log#6`)
- orders-api: http\_5xx\_rate went from 0.0045 to 0.18. (`metrics.json#2`, `metrics.json#3`, `metrics.json#4`)
- orders-api: request\_latency\_p95\_ms went from 177.5 to 1450. (`metrics.json#8`, `metrics.json#9`, `metrics.json#10`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: orders-api should stop failing this way: Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10.
- If not: Requests keep queueing for a connection and time out.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm database.max\_connections is 10 now.
- Confirm the failure is still happening: connection pool utilisation.
- Compare connections in use with the configured limit, per instance.
- List configuration changes to pool size, instance count and database limits.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| connection pool utilisation | 220% of the limit | about 44% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| http\_5xx\_rate on orders-api | 0.17 | near 0.0045, its level before the incident | at most 0.0095 | above 0.0095 | Derived from the retrieved samples. |
| request\_latency\_p95\_ms on orders-api | 1390 | near 177.5, its level before the incident | at most 266 | above 266 | Derived from the retrieved samples. |
| the original error | 5 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: database.max\_connections = 50. In force until chg-1042.

Roll back if any of these happens:

- connection pool utilisation is not below 85%
- http\_5xx\_rate on orders-api is not at most 0.0095
- request\_latency\_p95\_ms on orders-api is not at most 266
- A downstream component starts to fail.

1. Set database.max\_connections on orders-api back to 10.
2. Confirm the running value is 10.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Requests keep queueing for a connection and time out.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## Check of the plan

Result: **pass**. If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis.

- PASS: the plan is complete. It has an action, validation criteria and a rollback, and nothing was executed.
- PASS: every cited record was retrieved. 14 cited record(s) exist.
- PASS: the proposed values come from the evidence. 50 is recorded as the value before the change. (`changes.json#2`)
- PASS: criterion 'connection pool utilisation'. Passes if below 85%. This was not so in the incident, and is so in normal operation. (`changes.json#2`, `logs/events.log#4`)
- PASS: criterion 'http\_5xx\_rate on orders-api'. Passes if at most 0.0095. This was not so in the incident, and is so in normal operation. (`metrics.json#2`, `metrics.json#3` and 1 more)
- PASS: criterion 'request\_latency\_p95\_ms on orders-api'. Passes if at most 266. This was not so in the incident, and is so in normal operation. (`metrics.json#8`, `metrics.json#9` and 1 more)
- PASS: criterion 'the original error'. Passes if 0 occurrences. This was not so in the incident, and is so in normal operation. (`logs/events.log#4`)
- PASS: the criteria can tell success from failure. At least one was violated during the incident.
- PASS: the procedure is complete. It says what to confirm first, for how long to watch, and that every measure must pass.
- PASS: the rollback restores the right state. It goes back to 10. (`changes.json#2`)
- PASS: the rollback conditions agree with the criteria. Each is a criterion that was not met, or a new failure downstream.
- Assumed: connection pool utilisation: 85% is a review policy limit, not taken from the evidence.
- Assumed: Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer: Review policy default, not taken from the evidence.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 5 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of database connections |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 6 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | chg-1042 changed database.max\_connections on orders-api from 50 to 10 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. |
| trigger seen by a second origin | 0.10 of 0.10 | 3 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **pass**. If any check fails, no change is recommended.

- PASS: every citation exists. 17 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 09:06:00, first sign at 09:07:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. orders-api is orders-api itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- PASS: no record is from the future. None is.
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 1.00.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| change-tracker | abstains | The cause could no longer be established. |
| config-pipeline | unchanged | Same cause and grade. |
| metrics-collector | unchanged | Same cause and grade. |
| orders-api | unchanged | Same cause and grade. |

## Missing evidence

- a dependency map

## Investigation steps

Adaptive selection over a frozen evidence capture. Everything was captured before the first step. The loop chose which of it to read, and fetched nothing new from the investigated system.

1. Read `signals.json`. What was reported as abnormal? 2 record(s); none cited yet. No change to the verdict.
2. Read `metrics.json`. Did orders-api actually fail? 36 record(s); 11 now cited (metrics.json\#14, metrics.json\#15, metrics.json\#16). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in orders-api? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `logs/events.log`. What would settle this? orders-api received more work than usual. 10 record(s), 5 showing failure; 6 now cited (logs/events.log\#3, logs/events.log\#4, logs/events.log\#5). Supports the explanation: mechanism seen by a second origin, trigger seen by a second origin.
5. Read `config/app.yaml`. The diagnosis rests on change-tracker. Does anything else agree? 8 record(s); 1 now cited (config/app.yaml\#4). Consistent with the explanation; no change to its grade.

Every readable source was read. Reads: 5 in this round, 5 of at most 25 for the whole case.

### How the explanations changed

- orders-api received more work than usual. Unresolved (step 2).
- chg-1042 changed database.max\_connections on orders-api from 50 to 10, and this caused it. Selected (step 3).
- chg-1039 changed retry.max\_attempts on notifications-worker from 3 to 5, and this caused it. Rejected (step 3).

### Still open

- What would settle this? orders-api received more work than usual.
- The diagnosis rests on change-tracker. Does anything else agree?

### Doubts about the times

- 12 event(s) follow another so closely, by another clock, that their order is not known.

### Known limitations

- Held at MEDIUM. HIGH needs two origins that are VERIFIED\_INDEPENDENT. Two origins were recorded here, but whether they are independent is not verified, and a relation that is UNKNOWN or only declared does not count.
- The change history behind the named cause is not complete, see change\_history. A change that no record shows cannot be ruled out.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `9947f3441835c4d35e713932b9edf801c83294dd794b17d5ce9cb4a0cbed3d1e`
- Nothing was executed. Corroborix has no means of changing the investigated system.
