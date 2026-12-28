# Approval package: incident-15-9cfac302b6, revision 1

**Package:** PKG-CE3EE8A0EDD8  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

depot\_worker crashed on an unhandled code error, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:14:00Z: depot\_worker crashed on an unhandled code error: depot\_worker: deadlock detected while updating lane\_totals (`app.log#2`)
2. **Symptom.** 2027-03-04T13:15:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | Something not in the evidence set off the failure of depot\_worker. | unresolved | Every explanation that could be tested was rejected. Missing: what changed for depot\_worker before the first failure; a second origin that confirms the failure; a dependency map. |  |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `app.log#2` and 1 more) |  (`changes.json#1`) |
| H3 | CHG-411 changed log.retention\_days on depot\_worker from 7 to 14, and this caused it. | rejected | This kind of change does not lead to this failure. |  (`changes.json#2`, `app.log#2` and 1 more) |  (`changes.json#2`) |

## What is known

**Observed**

- depot\_worker crashed on an unhandled code error: depot\_worker: deadlock detected while updating lane\_totals (`app.log#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker crashed on an unhandled code error, but what set this off is not established. (`app.log#2`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)
- CHG-411 changed log.retention\_days on depot\_worker from 7 to 14: This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Compare the failing function with the last release that worked.
2. Reproduce with a masked copy of the failing input.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`app.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: The same input keeps crashing the component.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.00 of 0.15 | no trigger established |
| failure would not have happened otherwise | 0.00 of 0.20 | no trigger to test |
| trigger seen by a second origin | 0.00 of 0.10 | no trigger established |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 2 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`app.log#2`, `alert.json#1`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.40.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |

## Missing evidence

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); none cited yet. Ruled out 2 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `8d2afbabe7810eaacec57b287e7ba4b31a9152e336f9e7fb3fcb4770105ba287`
- Nothing was executed. Corroborix has no means of changing the investigated system.
