# Approval package: incident-11-3526041bcc, revision 1

**Package:** PKG-AB675833A6D6  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.60)  
**Severity:** SEV2 (the alert is marked high; requests or capacity are affected; 1 component(s) depend on it)  
**Failure domain:** API failure, rate limit or dependency issue  
**Decision:** PENDING

depot\_worker failed because a service it calls was down: vendor API returned 503 service unavailable after 5 attempts. weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began.

## Causal chain

1. **Trigger.** 2027-03-04T13:03:00Z: weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began. (`dependencies.json#2`, `dependencies.json#1`)
2. **Mechanism.** 2027-03-04T13:05:00Z: depot\_worker failed because a service it calls was down: vendor API returned 503 service unavailable after 5 attempts (`logs/client.jsonl#1`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert feed\_missing was raised. (`alert.json#1`)
4. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#3`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began. | selected | It was unhealthy first. |  (`dependencies.json#2`, `dependencies.json#1`) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `logs/client.jsonl#1`) |  (`changes.json#1`) |
| H3 | weather-vendor-api failed first and passed the problem on to depot\_worker. | unresolved | Nothing retrieved shows how weather-vendor-api was doing at the time. Missing: Runs, logs or traces of weather-vendor-api from when it began. |  |  |

## What is known

**Observed**

- weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began. (`dependencies.json#2`, `dependencies.json#1`)
- depot\_worker failed because a service it calls was down: vendor API returned 503 service unavailable after 5 attempts (`logs/client.jsonl#1`)
- The alert feed\_missing was raised. (`alert.json#1`)

**Concluded**

- depot\_worker failed because a service it calls was down: vendor API returned 503 service unavailable after 5 attempts. weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began. (`dependencies.json#2`, `dependencies.json#1`, `logs/client.jsonl#1` and 2 more)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#3`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- Runs, logs or traces of weather-vendor-api from when it began
- a second origin that confirms the failure

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Contact the owner of weather-vendor-api, and rerun depot\_worker once it recovers.** (`dependencies.json#2`, `dependencies.json#1`)

- Basis: No value is proposed: nothing here needs changing.

1. Confirm that weather-vendor-api is still DOWN.
2. Keep the last good output in use.
3. Rerun depot\_worker after recovery.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.60).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:dependencies.json, weather-vendor-api. Check that source first.
- Reversibility, low: No configuration or code changes.
- Blast radius, low: 1 component(s) depend on depot\_worker. (`dependencies.json#3`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | low | low | No configuration or code changes. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | Only work that failed is repeated. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`dependencies.json#3`) |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | low | medium | Nothing needs undoing. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`logs/client.jsonl#1`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: Output stays at its last good version until then.
- If not: Data from this dependency keeps missing its schedule.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`dependencies.json#3`)

### Validation

Before:

- Confirm the failure is still happening: dependency error rate.
- Check the called service's status and its own logs.
- Confirm whether other callers are affected.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: Nothing is changed, so nothing has to be restored.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Stop the rerun.
2. Keep the last good output in use.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.


## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | failed because a service it calls was down |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | weather-vendor-api feeds depot\_worker and was already recorded as DOWN when the failure began. |
| failure would not have happened otherwise | 0.05 of 0.20 | it was unhealthy first, but its effect was not measured |
| trigger seen by a second origin | 0.00 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 3 cited record(s) are. A clock may be wrong. (`dependencies.json#2`, `logs/client.jsonl#1` and 1 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.60.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:dependencies.json | abstains | The cause could no longer be established. |
| weather-vendor-api | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/client.jsonl`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/client.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `dependencies.json`. What does depot\_worker depend on? 4 record(s); 3 now cited (dependencies.json\#2, dependencies.json\#1, dependencies.json\#3). The leading explanation changed.
4. Read `changes.json`. Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Ruled out 1 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e2f6bd64fdb6a1c947c50baf1d078d8f9bd201f494f754458d1500540096f252`
- Nothing was executed. Corroborix has no means of changing the investigated system.
