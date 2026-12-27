# Approval package: mvp-incident-ece58a3200, revision 1

**Verdict:** confirmed incident  
**Confidence:** HIGH (1.00)  
**Severity:** SEV3 (requests or capacity are affected)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

chg-1042 changed database.max\_connections on orders-api from 50 to 10. As a result, orders-api ran out of database connections. Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10.

## Causal chain

1. **Trigger.** 2026-01-15T09:06:00Z: chg-1042 changed database.max\_connections on orders-api from 50 to 10. (`changes.json#2`, `logs/events.log#3`, `config/app.yaml#4`)
2. **Mechanism.** 2026-01-15T09:06:00Z: Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. (`changes.json#2`, `logs/events.log#4`)
3. **Mechanism.** 2026-01-15T09:07:00Z: orders-api ran out of database connections: orders-api instance=orders-api-1 "connection acquisition timed out after 3000ms pool\_utilization=0.94" (`logs/events.log#4`, `logs/events.log#5`, `logs/events.log#6`, `logs/events.log#7`, `logs/events.log#8` and 1 more)
4. **Symptom.** 2026-01-15T09:10:00Z: orders-api: http\_5xx\_rate moved from 0.0045 to 0.18 (`metrics.json#2`, `metrics.json#4`, `metrics.json#5`)
5. **Symptom.** 2026-01-15T09:08:00Z: orders-api: request\_latency\_p95\_ms moved from 177.5 to 1450 (`metrics.json#8`, `metrics.json#9`, `metrics.json#10`)
6. **Symptom.** 2026-01-15T09:12:00Z: The alert http\_5xx\_rate was raised. (`signals.json#1`)
7. **Symptom.** 2026-01-15T09:12:10Z: The alert request\_latency\_p95\_ms was raised. (`signals.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 60 s before the first failure. |
| place | PASS | The change was made to orders-api itself. |
| compatibility | PASS | A change to 'max\_conn' can lead to this failure. |
| counterfactual | PASS | Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10. |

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

- Diagnosis confidence, low: The diagnosis is graded HIGH (1.00).
- Diagnosis stability, medium: The cause cannot be established without change-tracker. Check that source first.
- Reversibility, low: One recorded value changes, and 10 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.
- Shared limit, low: 2 instance(s) x 50 = 100, against a limit of 200 on orders-db. (`logs/events.log#10`, `config/app.yaml#2`)

### Impact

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

| Measure | Expect | Pass if | Basis |
|---|---|---|---|
| connection pool utilisation | about 44% at the same demand | below 85% | Calculated: observed demand divided by the proposed limit. |
| http\_5xx\_rate on orders-api | near 0.0045, its level before the incident | at most 0.0221 | Derived from the retrieved samples. |
| request\_latency\_p95\_ms on orders-api | near 177.5, its level before the incident | at most 305 | Derived from the retrieved samples. |
| the original error | none | 0 occurrences | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Roll back if any of these happens:

- connection pool utilisation is not below 85%
- http\_5xx\_rate on orders-api is not at most 0.0221
- request\_latency\_p95\_ms on orders-api is not at most 305
- A downstream component starts to fail.

1. Set database.max\_connections on orders-api back to 10.
2. Confirm the running value is 10.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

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

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| change-tracker | abstains | The cause could no longer be established. |
| config-pipeline | unchanged | Same cause and grade. |
| metrics-collector | weaker | Same cause, HIGH to MEDIUM. |
| orders-api | weaker | Same cause, HIGH to MEDIUM. |

## Missing evidence

- a dependency map

## Investigation steps

1. Read `signals.json`. What was reported as abnormal? 2 record(s); none cited yet. No change to the verdict.
2. Read `logs/events.log`. Did orders-api actually fail? 10 record(s), 5 showing failure; 5 now cited (logs/events.log\#4, logs/events.log\#5, logs/events.log\#6). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in orders-api? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `metrics.json`. Everything about the failure comes from one origin (orders-api). Does another agree? 36 record(s); 7 now cited (metrics.json\#14, metrics.json\#2, metrics.json\#4). Supports the explanation: mechanism seen by a second origin.
5. Read `config/app.yaml`. The diagnosis rests on change-tracker. Does anything else agree? 8 record(s); 1 now cited (config/app.yaml\#4). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `d6267ba3e32722ed7d90c8324650c2ad9ec77ac6396216db17379e88bdeb5bae`
- Nothing was executed. Corroborix has no means of changing the investigated system.
