# Approval package: shipment-platform-2026-12-29-154919-a4c3df26da, revision 1

**Package:** PKG-06B5D06431DF  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.65)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV2 (requests or capacity are affected; 1 downstream component(s) already failing)  
**Failure domain:** SQL or transformation error  
**Decision:** SENT_BACK by First approver at 2026-12-29T15:51:50Z: Do the metrics of revenue-warehouse show the same slowdown?

CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False. As a result, rates-db took longer to answer the same lookups. rates-db was in its normal range before the change and left it afterwards.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2026-12-29T15:49:13Z (first) | charge-pricing | run\_duration\_seconds | latency | 0.4954 | 0.2561 | 0.3841 | persistent |
| 2026-12-29T15:49:13Z | rates-db | own duration of SELECT rate\_history in ms | latency | 490.8 | 250.3 | 375.45 | persistent |

## Where the time goes

From 454 spans in 70 traces. Own time is a span's duration without the time its children were running.

- rates-db, SELECT rate\_history: normally 250.3 ms, now 490.8 ms, **abnormal** (`charge-pricing/traces.json#110`, `charge-pricing/traces.json#328` and 2 more)
- revenue-warehouse, revenue-warehouse run: normally 4.8 ms, now 4.2 ms (`revenue-warehouse/traces.json#47`)
- charge-pricing, charge-pricing run: normally 3.6 ms, now 4.1 ms (`charge-pricing/traces.json#380`)
- ops-dashboard, ops-dashboard run: normally 2.4 ms, now 2.2 ms (`ops-dashboard/traces.json#24`)
- charge-pricing, GET /output: normally 0.0 ms, now 0.0 ms (`charge-pricing/traces.json#381`)
- revenue-warehouse, GET /output: normally 0.0 ms, now 0.0 ms (`revenue-warehouse/traces.json#48`)

Slowest recent trace: charge-pricing (495.3 ms) > rates-db (490.2 ms)

## Causal chain

1. **Trigger.** 2026-12-29T15:49:05Z: CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False. (`charge-pricing/changes.json#2`, `charge-pricing/config.json#6`, `charge-pricing/logs.json#17`)
2. **Mechanism.** 2026-12-29T15:49:13Z: rates-db took longer to answer the same lookups: own duration of SELECT rate\_history in ms moved from 250.3 to 490.8 (`charge-pricing/traces.json#110`, `charge-pricing/traces.json#328`, `charge-pricing/traces.json#346`, `charge-pricing/traces.json#371`)
3. **Impact.** 2026-12-29T15:49:13Z: charge-pricing was affected downstream: run\_duration\_seconds moved from 0.2561 to 0.4954 (`charge-pricing/metrics.json#49`, `charge-pricing/metrics.json#61`, `charge-pricing/metrics.json#62`, `charge-pricing/traces.json#1`)
4. **Impact.** At risk downstream, with no failure observed yet: revenue-warehouse, ops-dashboard. (`charge-pricing/traces.json#1`, `revenue-warehouse/dependencies.json#1`, `ops-dashboard/dependencies.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 s before the first failure. |
| place | PASS | The change was made to rates-db itself. |
| compatibility | PASS | A change to 'index' can lead to this failure. It took away what the failure reports as missing. |
| counterfactual | SUPPORTED | rates-db was in its normal range before the change and left it afterwards. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False, and this caused it. | selected | rates-db was in its normal range before the change and left it afterwards. |  (`charge-pricing/changes.json#2`, `charge-pricing/traces.json#1`) |  |
| H2 | CHG-b5c49f59 changed log.retention\_days on charge-pricing from 14 to 30, and this caused it. | rejected | charge-pricing has no known link to rates-db. This kind of change does not lead to this failure. |  (`charge-pricing/changes.json#1`, `charge-pricing/traces.json#1`) |  (`charge-pricing/changes.json#1`) |
| H3 | rates-db received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of rates-db. |  |  |

## What is known

**Observed**

- CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False. (`charge-pricing/changes.json#2`, `charge-pricing/config.json#6`, `charge-pricing/logs.json#17`)
- rates-db took longer to answer the same lookups: own duration of SELECT rate\_history in ms moved from 250.3 to 490.8 (`charge-pricing/traces.json#110`, `charge-pricing/traces.json#328`, `charge-pricing/traces.json#346` and 1 more)
- charge-pricing was affected downstream: run\_duration\_seconds moved from 0.2561 to 0.4954 (`charge-pricing/metrics.json#49`, `charge-pricing/metrics.json#61`, `charge-pricing/metrics.json#62` and 1 more)

**Concluded**

- CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False. As a result, rates-db took longer to answer the same lookups. rates-db was in its normal range before the change and left it afterwards. (`charge-pricing/changes.json#2`, `charge-pricing/config.json#6`, `charge-pricing/logs.json#17` and 3 more)
- A change to 'index' can lead to this failure. It took away what the failure reports as missing. (`charge-pricing/changes.json#2`)
- rates-db was in its normal range before the change and left it afterwards. (`charge-pricing/changes.json#2`, `charge-pricing/traces.json#1`)
- At risk downstream, with no failure observed yet: revenue-warehouse, ops-dashboard. (`charge-pricing/traces.json#1`, `revenue-warehouse/dependencies.json#1`, `ops-dashboard/dependencies.json#1`)

**Taken for granted**

- Clocks of different sources agree to within 5 minutes. A smaller gap between two sources does not prove an order.
- The earlier readings show normal behaviour. No longer history was retrieved.
- The retrieved dependencies are complete.

**Not known**

- Request or input volume of rates-db
- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Changes that do not explain this failure

- CHG-b5c49f59 changed log.retention\_days on charge-pricing from 14 to 30: charge-pricing has no known link to rates-db.; This kind of change does not lead to this failure. (`charge-pricing/changes.json#1`)

## Recommendation

**Set rates-db.index\_new\_rows on rates-db back from False to True.** (`charge-pricing/changes.json#2`, `charge-pricing/traces.json#1`, `charge-pricing/config.json#6`, `charge-pricing/logs.json#17`)

- Setting: rates-db.index\_new\_rows on rates-db
- Now: False
- Proposed: True
- Basis: True is the value recorded before CHG-d0ec45b0.

1. Confirm rates-db.index\_new\_rows is still False on rates-db.
2. Change rates-db.index\_new\_rows to True through the normal release process.
3. Check that rates-db has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without charge-pricing. Check that source first.
- Reversibility, low: One recorded value changes, and False can be put back. (`charge-pricing/changes.json#2`)
- Blast radius, medium: 3 component(s) depend on rates-db. (`charge-pricing/traces.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | low | medium | rates-db took the last change to this setting without a restart. (`charge-pricing/logs.json#17`) |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-d0ec45b0. (`charge-pricing/changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 3 component(s) depend on rates-db. (`shipment-ingest/dependencies.json#1`) |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | False can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- rates-db: own duration of SELECT rate\_history in ms went from 250.3 to 490.8. (`charge-pricing/traces.json#110`, `charge-pricing/traces.json#328`, `charge-pricing/traces.json#346`)
- charge-pricing: run\_duration\_seconds went from 0.2561 to 0.4954. (`charge-pricing/metrics.json#49`, `charge-pricing/metrics.json#61`, `charge-pricing/metrics.json#62`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses ops-dashboard may see old, slow or missing results.
- If applied: rates-db should stop failing this way: rates-db was in its normal range before the change and left it afterwards.
- If not: Lookups keep getting slower as the table grows, until they reach their time limit and the work fails.
- Components downstream: 3
- Already failing: charge-pricing (`charge-pricing/metrics.json#49`, `charge-pricing/metrics.json#61`, `charge-pricing/metrics.json#62`)
- At risk: rates-db to charge-pricing to revenue-warehouse (`charge-pricing/traces.json#1`, `revenue-warehouse/dependencies.json#1`)
- At risk: rates-db to charge-pricing to revenue-warehouse to ops-dashboard (`charge-pricing/traces.json#1`, `revenue-warehouse/dependencies.json#1`, `ops-dashboard/dependencies.json#1`)

### Validation

Before:

- Confirm rates-db.index\_new\_rows is False now.
- Confirm the failure is still happening: time per lookup.
- Compare the query plan with the one from before the slowdown.
- Check for dropped indexes, stale statistics and table growth.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| run\_duration\_seconds on charge-pricing | 0.4954 | near 0.2561, its level before the incident | at most 0.384 | above 0.384 | Derived from the retrieved samples. |
| own duration of SELECT rate\_history in ms on rates-db | 490.8 | near 250.3, its level before the incident | at most 375 | above 375 | Derived from the retrieved samples. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: rates-db.index\_new\_rows = True. In force until CHG-d0ec45b0.

Roll back if any of these happens:

- run\_duration\_seconds on charge-pricing is not at most 0.384
- own duration of SELECT rate\_history in ms on rates-db is not at most 375
- A downstream component starts to fail.

1. Set rates-db.index\_new\_rows on rates-db back to False.
2. Confirm the running value is False.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Lookups keep getting slower as the table grows, until they reach their time limit and the work fails.
- Limit of this rollback: It does not repair anything written while the change was live.

## Check of the plan

Result: **pass**. If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis.

- PASS: the plan is complete. It has an action, validation criteria and a rollback, and nothing was executed.
- PASS: every cited record was retrieved. 13 cited record(s) exist.
- PASS: the proposed values come from the evidence. True is recorded as the value before the change. (`charge-pricing/changes.json#2`)
- PASS: criterion 'run\_duration\_seconds on charge-pricing'. Passes if at most 0.384. This was not so in the incident, and is so in normal operation. (`charge-pricing/metrics.json#49`, `charge-pricing/metrics.json#61` and 1 more)
- PASS: criterion 'own duration of SELECT rate\_history in ms on rates-db'. Passes if at most 375. This was not so in the incident, and is so in normal operation. (`charge-pricing/traces.json#110`, `charge-pricing/traces.json#328` and 1 more)
- PASS: the criteria can tell success from failure. At least one was violated during the incident.
- PASS: the procedure is complete. It says what to confirm first, for how long to watch, and that every measure must pass.
- PASS: the rollback restores the right state. It goes back to False. (`charge-pricing/changes.json#2`)
- PASS: the rollback conditions agree with the criteria. Each is a criterion that was not met, or a new failure downstream.
- Assumed: Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer: Review policy default, not taken from the evidence.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 0 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | took longer to answer the same lookups |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False |
| failure would not have happened otherwise | 0.10 of 0.20 | rates-db was in its normal range before the change and left it afterwards. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **pass**. If any check fails, no change is recommended.

- PASS: every citation exists. 13 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 15:49:05, first sign at 15:49:13. (`charge-pricing/changes.json#2`)
- PASS: the cause is connected to the failure. rates-db is rates-db itself. (`charge-pricing/changes.json#2`)
- PASS: each effect is downstream. 1 effect(s), each reachable from rates-db.
- PASS: records have a time. Every cited event does.
- PASS: no record is from the future. None is.
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. All retrieved spans fit together.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| charge-pricing | abstains | The cause could no longer be established. |
| ops-dashboard | unchanged | Same cause and grade. |
| revenue-warehouse | unchanged | Same cause and grade. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure

## Investigation steps

Adaptive retrieval from running services. Before the first step only the alert and the addresses were known. The loop chose one address at a time, and each answer was frozen when it arrived. Nothing was fetched for the diagnosis that is not listed as a step. The polling that raised the alert is not counted.

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `charge-pricing/metrics.json` (GET http://127.0.0.1:8204/evidence/metrics). Did charge-pricing actually fail? 105 record(s); 4 now cited (charge-pricing/metrics.json\#49, charge-pricing/metrics.json\#61, charge-pricing/metrics.json\#62). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `charge-pricing/traces.json` (GET http://127.0.0.1:8204/evidence/traces). Is charge-pricing slow itself, or waiting for something it calls? 381 record(s); 5 now cited (charge-pricing/traces.json\#110, charge-pricing/traces.json\#328, charge-pricing/traces.json\#346). The leading explanation changed.
4. Read `charge-pricing/changes.json` (GET http://127.0.0.1:8204/evidence/changes). What set off the failure in rates-db? 2 record(s); 1 now cited (charge-pricing/changes.json\#2). Found what set off the failure.
5. Read `charge-pricing/runs.json` (GET http://127.0.0.1:8204/evidence/runs). Would it have failed without this change? 21 record(s); none cited yet. Consistent with the explanation; no change to its grade.
6. Read `charge-pricing/config.json` (GET http://127.0.0.1:8204/evidence/config). Would it have failed without this change? 9 record(s); 1 now cited (charge-pricing/config.json\#6). Consistent with the explanation; no change to its grade.
7. Read `charge-pricing/logs.json` (GET http://127.0.0.1:8204/evidence/logs). Would it have failed without this change? 23 record(s); 1 now cited (charge-pricing/logs.json\#17). Consistent with the explanation; no change to its grade.
8. Read `charge-pricing/dependencies.json` (GET http://127.0.0.1:8204/evidence/dependencies). What depends on the failing component? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
9. Read `shipment-transform/changes.json` (GET http://127.0.0.1:8203/evidence/changes). Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
10. Read `carrier-feed/dependencies.json` (GET http://127.0.0.1:8201/evidence/dependencies). What else depends on it, directly or further down? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
11. Read `ops-dashboard/dependencies.json` (GET http://127.0.0.1:8206/evidence/dependencies). What else depends on it, directly or further down? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
12. Read `revenue-warehouse/dependencies.json` (GET http://127.0.0.1:8205/evidence/dependencies). What else depends on it, directly or further down? 1 record(s); 1 now cited (revenue-warehouse/dependencies.json\#1). Consistent with the explanation; no change to its grade.
13. Read `shipment-ingest/dependencies.json` (GET http://127.0.0.1:8202/evidence/dependencies). What else depends on it, directly or further down? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
14. Read `shipment-transform/dependencies.json` (GET http://127.0.0.1:8203/evidence/dependencies). What else depends on it, directly or further down? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
15. Read `carrier-feed/changes.json` (GET http://127.0.0.1:8201/evidence/changes). Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
16. Read `shipment-ingest/changes.json` (GET http://127.0.0.1:8202/evidence/changes). Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
17. Read `ops-dashboard/traces.json` (GET http://127.0.0.1:8206/evidence/traces). Some calls name a caller that was not retrieved. Who made them? 24 record(s); none cited yet. Consistent with the explanation; no change to its grade.
18. Read `revenue-warehouse/traces.json` (GET http://127.0.0.1:8205/evidence/traces). Some calls name a caller that was not retrieved. Who made them? 49 record(s); none cited yet. Consistent with the explanation; no change to its grade.
19. Read `carrier-feed/logs.json` (GET http://127.0.0.1:8201/evidence/logs). Does anything else about the components involved contradict this? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
20. Read `shipment-ingest/logs.json` (GET http://127.0.0.1:8202/evidence/logs). Does anything else about the components involved contradict this? 23 record(s); none cited yet. Consistent with the explanation; no change to its grade.

The read budget of 20 was used up. Reads: 20 in this round, 20 of at most 25 for the whole case. Requests sent to live services: 19.

### How the explanations changed

- For charge-pricing: charge-pricing received more work than usual. Unresolved (step 2), then withdrawn (step 3).
- For rates-db: rates-db received more work than usual. Unresolved (step 3).
- For rates-db: CHG-d0ec45b0 changed rates-db.index\_new\_rows on rates-db from True to False, and this caused it. Selected (step 4).
- For rates-db: CHG-b5c49f59 changed log.retention\_days on charge-pricing from 14 to 30, and this caused it. Rejected (step 4).

### Still open

- Would it have failed without this change?
- What would settle this? rates-db received more work than usual.
- Everything about the failure comes from one origin (charge-pricing). Does another agree?
- Only one origin records the change. Did it really take effect?
- The diagnosis rests on charge-pricing. Does anything else agree?

Not read (23): `carrier-feed/runs.json`, `carrier-feed/metrics.json`, `carrier-feed/config.json`, `carrier-feed/traces.json`, `shipment-ingest/runs.json`, `shipment-ingest/metrics.json`, `shipment-ingest/config.json`, `shipment-ingest/traces.json`, `shipment-transform/logs.json`, `shipment-transform/runs.json`, `shipment-transform/metrics.json`, `shipment-transform/config.json`, `shipment-transform/traces.json`, `revenue-warehouse/logs.json`, `revenue-warehouse/runs.json`, `revenue-warehouse/changes.json`, `revenue-warehouse/metrics.json`, `revenue-warehouse/config.json`, `ops-dashboard/logs.json`, `ops-dashboard/runs.json`, ...

### Doubts about the times

- 5 event(s) follow another so closely, by another clock, that their order is not known.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `42d61150da66c9d046b38da00614cfedfbaa149bb886c3da459168dbfa22db20`
- Nothing was executed. Corroborix has no means of changing the investigated system.
