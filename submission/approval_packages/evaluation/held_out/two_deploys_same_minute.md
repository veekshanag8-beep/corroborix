# Approval package: incident-13-15f411b364, revision 1

**Package:** PKG-0D709E9C3E92  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.60)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

depot\_worker crashed on an unhandled code error. Several changes explain this equally well: DEP-A on depot\_worker: Deploy pricing module 2.1; DEP-B on depot\_worker: Deploy routing module 3.4.

## Causal chain

1. **Trigger.** 2027-03-04T13:05:00Z: DEP-A on depot\_worker: Deploy pricing module 2.1. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:09:00Z: depot\_worker crashed on an unhandled code error: depot\_worker: KeyError: 'lane' (`app.log#2`)
3. **Symptom.** 2027-03-04T13:10:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'deploy' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | DEP-A on depot\_worker: Deploy pricing module 2.1, and this caused it. | unresolved | It fits as well as at least one other change. |  (`changes.json#1`, `app.log#2` and 1 more) |  |
| H2 | DEP-B on depot\_worker: Deploy routing module 3.4, and this caused it. | unresolved | It explains the failure equally well. |  (`changes.json#2`, `app.log#2` and 1 more) |  |

## What is known

**Observed**

- DEP-A on depot\_worker: Deploy pricing module 2.1. (`changes.json#1`)
- depot\_worker crashed on an unhandled code error: depot\_worker: KeyError: 'lane' (`app.log#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker crashed on an unhandled code error. Several changes explain this equally well: DEP-A on depot\_worker: Deploy pricing module 2.1; DEP-B on depot\_worker: Deploy routing module 3.4. (`changes.json#1`, `app.log#2`, `alert.json#1`)
- A change to 'deploy' can lead to this failure. (`changes.json#1`)
- depot\_worker worked before the change and failed after it. (`changes.json#1`, `app.log#1`, `app.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Causes that remain possible

- DEP-B on depot\_worker: Deploy routing module 3.4 (`changes.json#2`)

## Recommendation

No change is recommended. Several changes explain the failure equally well.

1. Find which of these changes is responsible: DEP-A on depot\_worker: Deploy pricing module 2.1; DEP-B on depot\_worker: Deploy routing module 3.4.
2. Compare the failing function with the last release that worked.
3. Reproduce with a masked copy of the failing input.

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
| trigger fits in time, place and kind | 0.15 of 0.15 | DEP-A on depot\_worker: Deploy pricing module 2.1 |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.00 of 0.05 | 1 rival change(s), 0 conflict(s) |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:05:00, first sign at 13:09:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#1`, `app.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.60.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `2cbceaed944f81d5a994b3aba5af79d1d67666cdfc936d9120a7980aed001eb2`
- Nothing was executed. Corroborix has no means of changing the investigated system.
