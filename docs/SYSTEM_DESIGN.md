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

## Investigation

**Live services are asked one address at a time.** Before the first step, only the alert and the list of allowed addresses are known: whose each
one is, and what kind of evidence it serves. A read sends one GET (a second one if the first got no answer), masks the answer, freezes it in the case
folder and diagnoses again. What to ask next is decided after that. An address that was never asked stays `unread`, without a hash. Every request for the diagnosis is a step in
the trace, and a test compares the two using the server's own record. The polling that raises the alert is separate, and is not counted.

**A bundle is complete before the first step.** There the loop selects from frozen evidence and fetches nothing. The method line of each package says which of the two it was.

**A live case that is sent back goes on from what it knows.** The frozen answers of earlier rounds are loaded again, without a request and without using the
budget, except what the reviewer withdrew. The reads that are left go to the reviewer's question first, and to the component that it names.

| Part | Code | Does |
| --- | --- | --- |
| Orchestrator | `agent/loop.py` | Runs the steps and keeps the state |
| Evidence collection | `agent/collector.py` | Reads one source once. A failure becomes a result. Copies are skipped |
| Timeline | `agent/timeline.py` | Orders events, and says where clocks, gaps or conflicting times leave the order open |
| Hypothesis evaluation | `agent/ledger.py` | Asks `reasoning/hypotheses.py` after every read and keeps the history of each explanation |
| Quality control | `agent/quality.py` | Sets questions aside, decides when to stop, and describes what the answer stands on |
| Report | `approval/package.py`, `render.py` | Writes the trace into the package |

These are deterministic parts of one program. None of them grades evidence or names a cause: `reasoning/` does.

**Which question comes first.** Verdict, cause, support for the cause, rival changes in what failed or feeds it, who else is affected, whatever else could
contradict the answer, and last components with no known connection.

**What is known before a read.** Of a live address: its service and its kind of evidence. Of a bundle: when the sources are listed, each is scanned once for the names of components that some record declares, and for the kind of record it
holds. This index says where to look: a source that belongs to the component, one that mentions it, one of somebody else, or not known. It may order the reads and hold a
conclusion back. It keeps no text, value or time and cannot support a claim, and only what a counted read returns reaches the reasoning. A store without an index falls
back to file names.

**Which source answers it.** One that may belong to the incident before one of an unrelated component. Then: a new origin if the question is about agreement, the
best-fitting kind, a name that matches the component, the number of other open questions it could answer, a declared origin, the smaller file, the name.
This is a fixed order. It is not a measure of information, and no score is calculated.

**When it gives up on a question.** After 3 reads in a row that changed nothing. The search for contradictions is never given up this way. Without an
answer, questions that were set aside are asked again while the budget lasts.

| Stop | Meaning |
| --- | --- |
| `SUFFICIENT` | The answer is settled and no question about it is open |
| `NO_NEW_INFORMATION` | The questions that remain were set aside |
| `NO_USEFUL_ACTION` | No unread source fits an open question |
| `SOURCES_UNAVAILABLE` | Sources that could answer an open question could not be used |
| `ALL_READ` | Nothing is left to read |
| `READ_BUDGET` | The 20 reads of a round, or the 25 of a case, were used |
| `TIME_BUDGET` | Off by default, because the result would depend on the speed of the machine |

A stop never changes a grade, with one exception: while a source that may hold a relevant change or dependency was not read, is empty or cannot be read, a cause is
reported as a suspicion. The package lists the open questions and everything that was not read.

**Reads.** All rounds of a case share 25 reads, and one round takes at most 20. Sending a case back does not start the count again. When none is left, the decision is recorded and
no new round starts. Evidence that was already investigated is not read again.

**Changes that name what failed come first.** The index is asked whether an unread change names what the failure names, such as the missing column. This orders the reads and supports nothing.

**A change that was taken back** at least 5 minutes before the failure is not blamed, unless a later record puts it in force again. If the rollback was partial, elsewhere, undated or
just before the failure, the change stays undecided. A rollback that was only planned, or that failed, changes nothing.

**Known limits**

- The index knows a component only by a declared name. A source that names none is ranked as "not known", and one longer than 2,000,000 characters is scanned only that far.
- **Similar names are not one service.** `orders-prod` counts as `orders` only if a record declares it: an environment, a copy it names, or an alias. Otherwise the relation is
  unknown, a change to one is not accepted as the cause for the other, and the package asks for a record that settles it. A declaration counts wherever it stands, in a
  file of any name, but only in a field for it, such as `aliases`. Fields like `tags` or `related` declare nothing.
- **A name in a sentence can be part of a longer one.** "sena zono archive" may be another service than "sena zono". If the word beside a spaced name could belong to it and
  nothing on record settles that, the relation is unknown and the change stays undecided. A clear sentence with an unusual word order can therefore be held back too.
- **"No change explains it" needs a complete history.** Each package states the coverage for the failing component and everything that is known to feed it:

  | Coverage | Meaning |
  | --- | --- |
  | `COMPLETE` | Each of them is covered by a change log that was read, a dependency record names the component, and no relevant source is unread or unreadable |
  | `PARTIAL` | At least one is covered, but something of the above is missing |
  | `UNKNOWN` | Nothing that was read shows that any of them is covered |

  A log covers a component if it holds a change to it, states it in its scope (`services`, `coverage`), belongs to it (its record, folder or emitter), or is part of the record
  of its incident. That a log is the only one, or that it lists other services, shows nothing. A stated period has to reach from the last success to the failure.
  Only `COMPLETE` lets the package name the data itself as the cause. A log with one change to a service is still taken to hold the others too, unless it states a
  period or scope: nothing in a capture can prove that a log left nothing out.
- With many large sources, 20 reads are not enough to read everything about the components involved.
- **Independence is not verified, so this engine gives no HIGH grade for a cause.** HIGH needs two `VERIFIED_INDEPENDENT` origins, as in Level 1. A relation that is
  `UNKNOWN`, declared or dependent does not count, and nothing in the project can verify one yet. A finding that meets every other rule is held at MEDIUM, and the
  package says so.

**What a verifier would have to verify.** Names, labels, file hashes and an operator's word cannot do it: a hash shows that a file did not change, and not who observed
what it says. Two origins could be called verified if all of this is shown by something the evidence's producer cannot write itself:

| To show | Possible proof | Today |
| --- | --- | --- |
| Who recorded it | A signature by a key bound to that recorder, checked against a trusted list | Not recorded. An emitter is a label |
| That it was captured as recorded | A signed capture receipt with source, time and SHA-256 | A SHA-256, and for live sources the address and time, unsigned |
| That neither was derived from the other | Signed lineage from the recorder, with no common step | Not recorded |
| That both observed the event themselves | Different observation points, such as the caller's client and the database server, attested by the deployment | Not recorded |

If one is missing the relation stays `UNKNOWN`. Until producers sign what they record, a verifier would only turn assertions into `VERIFIED_INDEPENDENT`, so none is built.


## The check of the plan

There are two checks, and they are kept apart. `reasoning/verify.py` checks the diagnosis before there is a plan. The validation agent (`agent/validator.py`) runs after the
recommendation was written and before the package is sealed. It goes back to the retrieved records and to what detection measured, and shares no code with the planner.

| It asks | It fails if |
| --- | --- |
| Do the cited records exist? | One was never retrieved, is flagged, or is only context |
| Do the values come from the evidence? | The proposed value is not the one that the change record gives as the earlier one, or the words say something else |
| Can each criterion be tested? | It is not one of a few known forms, or pass and fail are not opposites |
| Is it about this incident? | Nothing of that name was measured, the incident would pass it, normal operation would not, or detection would still call the value abnormal |
| Is policy declared? | A number that is not in the evidence is not named as an assumption |
| Does the rollback fit? | It restores another state, or its conditions are not the missed criteria |

Whatever is missing or cannot be understood fails. Then the proposed change is withdrawn, only checks that read are left, the package says what was withdrawn and why, and it cannot
be approved, only rejected or sent back. The agent has no access to any system and applies nothing. It judges whether a plan can be checked, not whether it is wise: explanations in plain
words, such as notes and the limits of a rollback, are not judged.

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
- **Did it take place?** Each statement about a change is `COMPLETED`, `NOT_COMPLETED` or `UNCERTAIN` (`reasoning/occurrence.py`). Only `COMPLETED` is evidence of a change.

  | Label | Needs | Examples |
  | --- | --- | --- |
  | `COMPLETED` | A construction that ties the doing to the named thing, and no remark, place or time around it that is not understood | "Dropped x", "x was dropped", "The removal of x is done", "Drop x" as the title of a change |
  | `NOT_COMPLETED` | A denial, refusal, plan or condition | "x was not dropped", "Drop x once approved", "Skip the removal of x" |
  | `UNCERTAIN` | Anything else | "Drop x: vetoed by the data team", "Dropped x in staging", "Dropped x in my branch", "Drop x tonight", "The review of the removal of x is done" |

  The status of a record (`cancelled`, `planned`, `rolled_back`) counts too, also against recorded values. A change that was made and taken back is no evidence, because
  nothing shows that it was in effect at the failure. Whether a completed change can cause the failure is judged apart: tidying a script, or skipping a check that would not
  have kept out the fault, does not. The rules know a limited set of verbs and forms. An unusual
  opening or remark ends as `UNCERTAIN`, so a real change can stay a suspicion. The whole
  statement is read: a place counts if it is a known part of a running system, and a title that names a day or an hour announces a change. Unknown places are left open, so
  "dropped x in Snowflake" stays a suspicion. The rules that ask what kind of change it was get one plain form of it: "the removal of the index on x went live" reads as
  "remove the index on x". Giving access is never a reason for a refusal.
- **What shows it?** A description is one sentence by one author. Before a change can be named as the cause, `reasoning/backing.py` asks what else on record shows that it was in effect.

  | On record | The description | Accepted |
  | --- | --- | --- |
  | Nothing else | `COMPLETED`, every word of it is understood, and no phrase says where, for whom or by what means | yes |
  | Nothing else | `COMPLETED` with such a phrase, as in "dropped x from the feed" or "on host 7" | no, a suspicion |
  | Nothing else | Anything else, such as "dropped x during the offsite" | no, a suspicion |
  | A deployment status or a diff that touches the thing | `COMPLETED`, with words that are not understood | yes, unless it says where or for whom, or limits it |
  | The environment of the failure | `COMPLETED`, also with such a phrase | yes, unless words limit it, as in "for one customer" |
  | What was changed **and** that it was deployed | Unclear | yes, unless it places the change elsewhere, as in "in the simulator" |
  | The old and the new value | Not in doubt | yes |
  | Another environment, a feature branch, a dry run, a partial rollout, or a deployment after the failure | Any | no |

  Numbers that only the sentence states are not recorded values. A diff counts only if it carries the identity of the change. The environment of the change has to be that of the
  failure. These facts show that a change was in effect, not that it caused the failure: time, place, kind and effect are judged as before. A suspicion lists what would settle it.
  A phrase does not count if it only names the thing ("the index on x"), gives a value ("from integer to text"), a new name or a date. The form decides, not a list of places.
  Limits: the known words are a list, so real changes in unusual words stay suspicions, and a status or a diff is believed as recorded. A false record is not detected.
- **Which type?** A type error counts as an effect of a change only if the change states the same field and both types of the error, in the direction that causes it. If one
  of these is missing, denied or reverted, the change stays a suspicion.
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

HIGH for the cause also needs a passing counterfactual, two `VERIFIED_INDEPENDENT` origins and no conflict.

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
