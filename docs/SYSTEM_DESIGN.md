# System design

The rules and limits behind each decision. The overview is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Detection

A service opens a case when one of these holds. The limits are in `backend/examples/platform.yaml`.

| Signal | Rule |
| --- | --- |
| Failing | 2 failed runs in a row |
| Comes and goes | 3 separate failures in the last 10 runs, counted from the last recovery |
| Slow or out of range | 3 readings in a row outside the normal range, with at least 9 readings to learn from |
| Silent | 2 polls in a row without an answer. Each failed read is tried twice |

**Normal range.** The baseline is the median of the first third of the readings. The allowed margin is the larger of four robust
standard deviations (1.4826 × median absolute deviation) and half the baseline. Shares need at least 5 points, durations at
least 0.1 s. A limit stated in the evidence is used as well.

**Onset.** The incident starts at the current unbroken group of abnormal readings. Earlier blips are reported as transient and do not move the start, even just before it.

**Each abnormal signal records** the metric, class, component, observed value, baseline, threshold, first deviation, persistence
(`PERSISTENT`, `INTERMITTENT`, `RECOVERED`, `TRANSIENT`) and the reason.

## Traces

Accepted: OpenTelemetry JSON and flat span records.

- Spans are joined into call trees by trace and parent ID. A missing parent is reported, never guessed.
- **Own time** is a span's duration without the time its children were running, so a caller is not blamed for waiting.
- If the span of a call that an operation always makes is missing, that trace is left out: waiting would pass for own work.
- An operation needs 6 calls, and a change of at least 10 ms, before it can be abnormal.
- It must be slow in 3 calls, so one hiccup is not enough. The exception: a call that added at least 70% of its caller's extra time.
- A dependency is blamed only if its delay is large enough. If a call takes *k* times as long, its caller takes at most *k* times as long.
- Own time leaves out waiting, so a rise in it is never reported as an effect of something slow upstream.
- A server that refuses a request (4xx) has not failed. The caller has. This is the OpenTelemetry convention.
- Calls between services become the dependency map.

## Cause

Failures are matched to mechanisms in nine YAML files, one per failure class. Each change from the last 72 hours then takes four tests:

| Test | Passes when |
| --- | --- |
| Order | It came before the first sign, and the system did not keep working after it (up to 3 successes are allowed for limits that are only sometimes reached, if arithmetic proves the change) |
| Place | It was made to the failing component or to one that feeds it |
| Kind | This kind of change can cause this kind of failure |
| Counterfactual | Without it, the failure would not have happened. By arithmetic if there are numbers |

**Explanations compared.** The package lists only explanations that were really tested: each change, a failure passed on from
upstream, and more incoming work. Each is `SELECTED`, `LEADING`, `UNRESOLVED`, `LESS_LIKELY` or `REJECTED`, with evidence for,
against and missing.

**Outcomes.** `IDENTIFIED`, `SUSPECTED`, `AMBIGUOUS`, `MECHANISM_ONLY`, `UNDETERMINED`. Only `IDENTIFIED` can lead to a recommended change.

## Confidence

Two separate questions, each a sum of fixed points shown in the package. **Neither is a probability, and neither is calibrated.**

| Is something wrong? | Points | Is this the cause? | Points |
| --- | --- | --- | --- |
| A fault was observed | 0.35 | Failure observed | 0.15 |
| It lasts | 0.20 | Mechanism identified | 0.20 |
| More than one origin saw it | 0.25 | Mechanism seen by a second origin | 0.15 |
| Far outside normal | 0.10 | Trigger fits in time, place and kind | 0.15 |
| Evidence is fresh | 0.10 | Would not have happened otherwise | 0.20 |
| | | Trigger seen by a second origin | 0.10 |
| | | No rival or conflicting evidence | 0.05 |
| HIGH 0.80, MEDIUM 0.55 | | HIGH 0.85, MEDIUM 0.60 | |

HIGH for the cause also needs a passing counterfactual, two origins and no conflict.

**Challenge.** Each origin is removed in turn and the diagnosis is repeated. If the answer changes, the package names the origin.

## Verification

Eleven checks run on the finished diagnosis: citations exist, none is an injected instruction or old note, sources are
fingerprinted, the cause came first, it is connected, effects are downstream, records have a time, none is from the future,
nothing contradicts it, no broken trace is relied on, and the points add up. A `FAIL` turns the recommendation into read-only checks.

## Recommendation

Every value comes from a cited record or from arithmetic on one. Otherwise the package gives checks instead.

| Part | Contents |
| --- | --- |
| Action | Component, setting, current and proposed value, steps, reason |
| Risk | Seven areas, each with likelihood, severity and reason, or "the evidence does not say". The highest one decides |
| Impact | Observed (measured) and estimated (from the dependency map), kept apart |
| Validation | Current value, pass limit, fail limit and time window for each signal |
| Rollback | When, how, the last known-good value, and what a rollback cannot repair |

## Records

| Table | Rule |
| --- | --- |
| `packages` | Never changed or deleted (database triggers) |
| `decisions` | One per package revision, append-only, each chained to the one before by SHA-256 |
| `audit` | Append-only and chained: new packages, sign-ins, decisions and refused attempts |
| `accounts`, `sessions` | scrypt password hashes, hashed session tokens |

The same evidence with the same engine returns the existing package. A new revision ends the approval of the old one.
