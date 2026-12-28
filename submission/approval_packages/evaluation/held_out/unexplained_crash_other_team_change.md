# Approval package: incident-12-5a05b35d45, revision 1

**Package:** PKG-18574C23BBF5  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high; 1 component(s) depend on it)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

depot\_worker crashed on an unhandled code error, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:20:00Z: depot\_worker crashed on an unhandled code error: depot\_worker: Segmentation fault (core dumped) (`app.log#2`)
2. **Symptom.** 2027-03-04T13:21:00Z: The alert job\_failed was raised. (`alert.json#1`)
3. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | Something not in the evidence set off the failure of depot\_worker. | unresolved | Every explanation that could be tested was rejected. Missing: what changed for depot\_worker before the first failure; a second origin that confirms the failure. |  |  |
| H2 | REL-1 on invoice\_ingest: Release 5.0, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. |  (`changes.json#1`, `app.log#2` and 1 more) |  (`changes.json#1`) |
| H3 | REL-2 on route\_enricher: Release 6.0, and this caused it. | rejected | route\_enricher has no known link to depot\_worker. |  (`changes.json#2`, `app.log#2` and 1 more) |  (`changes.json#2`) |

## What is known

**Observed**

- depot\_worker crashed on an unhandled code error: depot\_worker: Segmentation fault (core dumped) (`app.log#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker crashed on an unhandled code error, but what set this off is not established. (`app.log#2`, `alert.json#1`, `dependencies.json#1`)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`dependencies.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure

## Changes that do not explain this failure

- REL-1 on invoice\_ingest: Release 5.0: invoice\_ingest has no known link to depot\_worker. (`changes.json#1`)
- REL-2 on route\_enricher: Release 6.0: route\_enricher has no known link to depot\_worker. (`changes.json#2`)

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Compare the failing function with the last release that worked.
2. Reproduce with a masked copy of the failing input.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`app.log#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: No system changes.
- If not: The same input keeps crashing the component.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`dependencies.json#1`)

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

- PASS: every citation exists. 3 cited record(s) were retrieved.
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
| file:dependencies.json | unchanged | Same cause and grade. |

## Missing evidence

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); none cited yet. Ruled out 2 other change(s).
4. Read `dependencies.json`. What does depot\_worker depend on? 1 record(s); 1 now cited (dependencies.json\#1). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `b3785f24d287175c3386ca0113723a8fbb2b19ac7d8d5639e53a3307edf32082`
- Nothing was executed. Corroborix has no means of changing the investigated system.
