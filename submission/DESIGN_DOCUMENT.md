# Corroborix design document

Team Cocobutter. SHAASTRA 2027, IIT Madras: Self-Healing Platform (FedEx SMART Center), Level 2.

## 1. Idea

One fault produces many alerts and log lines. A tool that counts them all becomes sure without learning anything. A tool that blames the latest change is often wrong. Corroborix rests on four rules:

1. **A cause must be tested, not matched.** A change is a cause only if it came first, is in the right place, can cause this failure, and the failure would not have happened without it.
2. **Count origins, not records.** Repeats from one source are one witness.
3. **Challenge the answer.** Remove each origin and diagnose again.
4. **Say when the evidence is too weak,** and list what is missing.

Corroborix only reads. A person decides, and a person applies the change.

## 2. Flow

```mermaid
flowchart LR
  E["Evidence"] --> I["Intake"] --> L["Investigation loop"] --> P["Approval package"] --> H{"Human"}
  H -- "send back" --> L
  H -- "approve / reject" --> S[("Decision log")]
```

**Intake.** Accepts a folder, ZIP, JSON file or live services. Every file gets a SHA-256 hash. Secrets and personal data are masked before anything else sees the text. Each record becomes one observation: kind, time, component, origin and source. Unreadable, missing or refused files are listed, not ignored.

**Detection.** The live monitor opens a case for repeated failures, failures that come and go, silence, or a metric that stays outside its normal range, even if nothing has failed. Normal is the median of earlier readings.

**Traces.** Spans are joined into call trees. Each service is judged on its own time, without the time it waited for others.

**Investigation loop.** At most 20 reads by default. After each read, Corroborix diagnoses again and lists the open questions, most useful first. Examples: did it fail? is the service that feeds it failing too? what set it off? would it have failed anyway? does a second origin agree? The planner picks the unread source that could answer the first one. Every step records why it was read, which explanation it tests, what was found and what changed. The loop stops when nothing unread could change the answer, or when the budget is used.

**Verification.** Eleven checks confirm that each citation exists, the order holds and the points add up. A failed check turns the recommendation into read-only checks.

**Package.** The complete result as JSON and as a readable report, with its own SHA-256.

## 3. Finding the cause

Failures are matched to mechanisms, such as "ran out of database connections". The nine failure classes are YAML files listing the signals, compatible changes, checks and consequences of each mechanism. A new class is a new file, not new code.

Failures are then grouped with the dependency map. A failure explained by one further up becomes its effect. Unrelated failures become separate incidents. Two kinds of failure in one component become two findings when different changes caused them. A slowdown without errors is an incident too, found by comparing each metric with its own earlier values. Failures from before the last successful run belong to an earlier episode.

Each retrieved change takes four tests:

| Test | Example result |
| --- | --- |
| **Order** | The change came 60 s before the first failure, and no run succeeded in between. |
| **Place** | The change was made to this service, or to one that feeds it. |
| **Kind** | A pool limit can cause connection failures. A log setting cannot. |
| **Counterfactual** | 22 connections were needed. That fits the old limit of 50, but not the new limit of 10. |

The last test uses arithmetic when the evidence has numbers. Otherwise it accepts "worked before, failed after" as weaker support. If demand was already above the old limit, the change is ruled out.

| Outcome | Meaning |
| --- | --- |
| Identified | One change passes all tests, the evidence itself states the cause, or demand grew with no change |
| Suspected | A change fits, but how it caused the failure is not shown |
| Ambiguous | Several changes fit equally well |
| Mechanism only | How it failed is known, but not why |
| Undetermined | Neither is known |

Only "identified" can lead to a recommended change. The others produce read-only checks. The package lists every explanation tested, with evidence for, against and missing.

## 4. Verdict and confidence

A false alarm needs positive evidence that work was fine, such as successful runs or announced work. Silence is not enough: it gives "insufficient evidence".

Two questions are graded apart: is something wrong, and is this the cause? The second adds fixed points for seven criteria, shown in every package. They include a second origin for the failure and a passing counterfactual. HIGH needs at least 0.85, a passing counterfactual, two origins and no conflicts. MEDIUM needs 0.60. **The score is not a probability.**

If removing one origin changes the answer, the package names that origin.

## 5. Recommendation and approval

A recommendation gives the current and proposed value, steps, risk, reach over several hops, consequences of acting and not acting, checks before and after, and rollback conditions. Values come from cited records or from arithmetic on them. Review policy, such as watching for 15 minutes, is labelled as policy. If a limit is shared by several instances, the total is checked too.

A package is pending, approved, rejected or sent back. A decision needs a signed-in approver, a reason and the package's SHA-256. Corroborix refuses a package that was changed, replaced or already decided. The name and role come from the server, not the request. Decisions and refused attempts are chained by hash in SQLite, so later edits show.

**Sending back** starts a new round. The reviewer can ask a question and withdraw sources they do not trust. The new package answers directly, for example: "Without metrics.json, the result changes from IDENTIFIED, HIGH to IDENTIFIED, MEDIUM."

**After approval nothing runs.** There is no executor in the code.

## 6. Security

- Masking happens at intake, so stored cases, reports and the dashboard hold masked text.
- Logs and tickets are data. Instructions found in them are flagged, shown and excluded as support. Tickets and past incidents give context, never proof.
- ZIP entries that escape the folder, links, encrypted files and decompression bombs are refused.
- Live reads use HTTP GET. In Docker, Corroborix is not on the platform's control network.
- Routes that accept uploads or decisions refuse requests from other websites and can require a token. Passwords are stored as scrypt hashes.

## 7. Models and reproducibility

**No AI model is used by default.** The same input gives the same diagnosis, offline and at no cost.

Optionally, Claude (`claude-opus-5-6`) can choose the reading order. It picks from a closed list, so it cannot invent a source, a cause or a fix. Its answers are validated, and the rules take over after two failures. The package records the model, prompt hash, calls and tokens. We tested this with a stand-in client, not the real service.

The evaluation uses fixed random seeds 1 to 3. Rules and limits are in the repository.

## 8. Results

All incidents are synthetic and written by us. On 20 held-out incidents with three variants each, scored once:

| Measure | Result |
| --- | --- |
| Verdict correct | 60/60 |
| Named causes that were right | 27/27 |
| Causes named, where one can be named | 27/39 |
| Abstained when no cause can be named | 21/21 |

Two earlier unseen sets scored worse (22 of 28 and 15 of 18 named causes right). Their misses led to general fixes. All first scores are in `evaluation/RESULTS.md`.

Counting every record as its own witness raised the grade in 6 of 246 cases. The effect is real but small, because a grade also needs a passing counterfactual.

**Live platform.** Six small services move shipment data from a partner feed to a dashboard. Judges change real settings, and real operations fail: connection limits, SQL, access roles, rate limits, code. The platform shares no code with the engine and does not tell it what was changed, except through the change log any real system would have.

## 9. Trade-offs

| Decision | Gain | Cost |
| --- | --- | --- |
| Rules make the diagnosis | Repeatable, offline, explainable | Unfamiliar wording is reported as unknown |
| Abstain rather than guess | No wrong cause on the held-out set | A third of nameable causes were not named |
| Fixed read budget | Predictable time and load | Some sources stay unread, and are listed |
| Record origins, do not verify them | Works with ordinary evidence | A hidden shared source can count twice |

## 10. Limitations and next steps

No production system has been connected. Everyday wording is often not recognised: on 27 outage summaries written by others, the failure type was right for 10 and wrong for 3. Confidence is not calibrated. Live watching learns what is normal from recent readings, so a daily busy hour can look like an incident. Next: evidence from real incidents, single sign-on, connectors for common monitoring tools, and a check for hidden shared origins.
