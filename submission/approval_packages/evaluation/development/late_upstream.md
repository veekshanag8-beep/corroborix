# Approval package: incident-13-ffd5b22f4e, revision 1

**Package:** PKG-D229F86D5DE9  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV2 (the alert is marked high; 2 downstream component(s) already failing)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20. As a result, depot\_worker ran out of storage. Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T12:49:00Z | depot\_worker | disk\_used\_gb | resource use | 20.0 | 60.0 | 30.0 | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:49:00Z: CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T12:49:00Z: Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. (`changes.json#2`, `metrics.json#2`)
3. **Mechanism.** 2027-03-04T13:01:00Z: depot\_worker ran out of storage: disk full: no space left on device while writing partition (`logs/pipeline.jsonl#1`)
4. **Impact.** 2027-03-04T13:09:00Z: invoice\_ingest was affected downstream: input partition from depot\_worker not available (`logs/pipeline.jsonl#2`, `topology.json#1`)
5. **Impact.** 2027-03-04T13:15:00Z: route\_enricher was affected downstream: upstream dataset invoice\_ingest is stale (`logs/pipeline.jsonl#3`, `topology.json#1`, `topology.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 12 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'disk' can lead to this failure. |
| counterfactual | PASS | Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20, and this caused it. | selected | Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. |  (`changes.json#2`, `logs/pipeline.jsonl#1` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `logs/pipeline.jsonl#1`) |  (`changes.json#1`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20. (`changes.json#2`)
- depot\_worker ran out of storage: disk full: no space left on device while writing partition (`logs/pipeline.jsonl#1`)
- invoice\_ingest was affected downstream: input partition from depot\_worker not available (`logs/pipeline.jsonl#2`, `topology.json#1`)
- route\_enricher was affected downstream: upstream dataset invoice\_ingest is stale (`logs/pipeline.jsonl#3`, `topology.json#1`, `topology.json#2`)

**Concluded**

- CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20. As a result, depot\_worker ran out of storage. Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. (`changes.json#2`, `metrics.json#2`, `logs/pipeline.jsonl#1` and 3 more)
- A change to 'disk' can lead to this failure. (`changes.json#2`)
- Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. (`changes.json#2`, `metrics.json#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- Request or input volume of depot\_worker
- a second origin that confirms the failure

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker. (`changes.json#1`)

## Recommendation

**Set scratch.disk\_gb on depot\_worker back from 20 to 200.** (`changes.json#2`, `metrics.json#2`)

- Setting: scratch.disk\_gb on depot\_worker
- Now: 20
- Proposed: 200
- Basis: 200 is the value recorded before CHG-88.

1. Confirm scratch.disk\_gb is still 20 on depot\_worker.
2. Change scratch.disk\_gb to 200 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and 20 can be put back. (`changes.json#2`)
- Blast radius, medium: 2 component(s) depend on depot\_worker. (`topology.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-88. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 2 component(s) depend on depot\_worker. (`topology.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 20 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`logs/pipeline.jsonl#1`)
- invoice\_ingest: 1 failure record(s). (`logs/pipeline.jsonl#2`)
- route\_enricher: 1 failure record(s). (`logs/pipeline.jsonl#3`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses route\_enricher may see old, slow or missing results.
- If applied: depot\_worker should stop failing this way: Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB.
- If not: Writes keep failing and buffered data may be lost.
- Components downstream: 2
- Already failing: invoice\_ingest (`logs/pipeline.jsonl#2`)
- Already failing: route\_enricher (`logs/pipeline.jsonl#3`)

### Validation

Before:

- Confirm scratch.disk\_gb is 20 now.
- Confirm the failure is still happening: storage utilisation.
- Find what grew: data, logs or temporary files.
- Check retention and cleanup jobs.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| storage utilisation | 310% of the limit | about 31% at the same demand | below 85% | 85% or more | Calculated: observed demand divided by the proposed limit. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: scratch.disk\_gb = 200. In force until CHG-88.

Roll back if any of these happens:

- storage utilisation is not below 85%
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set scratch.disk\_gb on depot\_worker back to 20.
2. Confirm the running value is 20.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Writes keep failing and buffered data may be lost.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of storage |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-88 changed scratch.disk\_gb on depot\_worker from 200 to 20 |
| failure would not have happened otherwise | 0.20 of 0.20 | Demand of about 62 GB (peak disk\_used\_gb before the change) fits the old limit of 200 GB (31% used) but not the new limit of 20 GB. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 7 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:49:00, first sign at 13:01:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#2`)
- PASS: each effect is downstream. 2 effect(s), each reachable from depot\_worker.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `metrics.json#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:metrics.json | weaker | Same cause, MEDIUM to LOW. |
| file:topology.json | unchanged | Same cause and grade. |
| invoice-ingest | unchanged | Same cause and grade. |
| route-enricher | unchanged | Same cause and grade. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/pipeline.jsonl`. Did route\_enricher actually fail? 3 record(s), 3 showing failure; 3 now cited (logs/pipeline.jsonl\#1, logs/pipeline.jsonl\#2, logs/pipeline.jsonl\#3). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `metrics.json`. Would it have failed without this change? 5 record(s); 1 now cited (metrics.json\#2). Supports the explanation: failure would not have happened otherwise.
5. Read `topology.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 2 record(s); 2 now cited (topology.json\#1, topology.json\#2). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `cd7ced6d7d5b7b3c53bc6866516eed6f37ceb33a016786e906fa18f1e5eb2b2a`
- Nothing was executed. Corroborix has no means of changing the investigated system.
