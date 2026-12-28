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

- **Timing alone is never a cause.** Something else must connect the change with the failure: a name, setting, file or version that the
  failure also shows, arithmetic, a measurement, or only the new version failing. Otherwise the change is at most `SUSPECTED`.
- **A fitting name or direction is not proof.** Each failure class states in its YAML file (`effects`) what has to become less, more or be
  replaced to bring it about. A value that moved that way makes a plausible suspect: more logging *can* fill a disk. To be `IDENTIFIED`,
  something has to show that it did: arithmetic, a new limit or name that the failure itself reports, or a measurement of what failed or ran
  out. A metric that only repeats the setting shows that it took effect, and nothing more. Also accepted is usage that broke from its earlier pace after the change. What the setting controls decides where it is measured: a small log clears it.
- **What was done to it?** A name that the change and the error share is not enough. The description has to say that the thing was altered in a way
  that can lead to this failure (`acts` in the YAML files). Its documentation, tests, logging or display do not count.
- **Why did the queue grow?** It grows by what arrives minus what is processed. Fewer workers are the cause only if a measured rate shows that as
  much arrived as before, that less was processed, and that each worker did not become slower. The queue alone fits other reasons as well.
- **Whose usage?** Others use the same disk, machine or quota (`shared_resource`). A total that rises is reported, but proves nothing. The
  reading has to belong to the component, its folder or what the setting controls.
- **How much of it?** For a disk that filled up, the growth of the log is compared with that of the disk: bytes beyond the earlier pace, over
  the same minutes. It explains the disk when the gap between the two is smaller than either of them, so when the log is the larger part and
  has not outgrown the disk by far. Without a common unit, a known interval or enough readings, the two are not compared and it stays a suspect.
- **Which access?** That a role of the same service was taken away is not enough. The change, the refusal or a record has to connect the role
  with the resource that was refused. If the refusal names no resource, that is listed as missing.
- **Which credential?** A service has several. A replaced one is a cause only if the error names it, its old version or the whole of what it is
  for, or a record shows it in use for the refused resource. If the error names only a service, a record has to show that this service is
  reached through what the credential is for, such as a gateway. Credential names in configuration files are masked, so those cannot show it.
- **Same thing?** Whole names are compared. `raw-images` and `raw-invoices` are two buckets, although they share a word.
- **Whose index?** An index belongs to one table. If the slow lookup names its table, the change or a record has to show that the index was on it.
  The name of a setting does not show that.
- **Gone is enough.** Only `gone` needs no measurement: the failure reports as missing what was taken away completely, such as the index
  or a column. It is never used for something that runs out.
- **Undone changes.** A change that was replaced before the failure began is ruled out. A change that restores a value the component worked
  with is not accepted, unless arithmetic convicts that value or the same failure was still going on when the value was last replaced.
- **Clocks.** Records of one origin are ordered exactly. Between two origins, a gap of 5 minutes or less does not prove an order: a change
  stamped just after the failure stays `UNRESOLVED`, and one stamped just before it is marked as resting on two clocks, and is never `HIGH`.
- **Earlier incidents.** Failures that a component had recovered from before the alert explain nothing now. They stay in the evidence and are
  listed as history. An incident stays open while a check, a metric or returning errors still show it.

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
