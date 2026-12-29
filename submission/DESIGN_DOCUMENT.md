# Corroborix design document

Team Cocobutter. SHAASTRA 2027, IIT Madras: Self-Healing Platform (FedEx SMART Center), Level 2.

One fault produces many alerts and log lines. A tool that counts them all becomes sure without learning anything. A tool that blames the latest change is often wrong. Corroborix tests each possible cause, counts independent origins instead of records, tries to disprove its own answer, and says when the evidence is too weak. It only reads. A person decides, and a person applies the change.

## 1. Architecture

![Evidence goes through intake, the investigation loop and verification into a sealed package. A person decides.](../docs/images/architecture.svg)

| Part | What it does | Code in `backend/corroborix` |
| --- | --- | --- |
| Monitor | Learns what is normal from earlier readings. Opens a case for repeated failures, faults that come and go, silence, or a lasting slowdown | `live/`, `intake/live.py` |
| Intake | Hashes, masks and parses every file into records with a time, component, origin and source | `intake/`, `security/` |
| Investigation | Chooses what to ask next, reads it, and diagnoses again, within 20 reads a round | `agent/`, `intake/live.py` |
| Reasoning | Causal tests, trace analysis, confidence, stability | `reasoning/`, `topology/` |
| Verification | 11 checks. A failed check turns the recommendation into read-only checks | `reasoning/verify.py` |
| Remediation | Recommendation with risk, validation criteria and rollback | `remediation/` |
| Validation agent | Checks that plan against the evidence before the seal. If it fails, the change is withdrawn and cannot be approved | `agent/validator.py` |
| Approval | Sealed package, signed-in decision | `approval/` |

It runs as one process with a SQLite file, a dashboard and a command line. These are stages of one program, not separate AI agents.

## 2. Investigation framework

After every read, Corroborix diagnoses again and lists its open questions, weakest link first. The planner reads the unread source most likely to answer the first one. Of a live service, only the address is known until then: one read is one GET request, and its answer is masked, frozen and diagnosed before the next is chosen. So two incidents with the same alert take different paths as soon as their first answers differ. A test compares the trace with the server's own request log. Typical questions are:

1. What was reported as abnormal, and did it actually fail?
2. Is the service that feeds it failing too?
3. What set off the failure, and would it have failed without that change?
4. Does a second, independent origin agree?
5. Could an unread source hold a rival cause?

The loop stops when nothing unread could change the answer, or the budget is used. Each step records its question, tool, address, what was found and which hypotheses changed. The dashboard shows exactly these records.

**Four tests for a cause.** Every retrieved change is a hypothesis, and must pass all four:

| Test | Example result |
| --- | --- |
| **Order** | The change came 60 s before the first failure |
| **Place** | It was made to this service, or to one that feeds it |
| **Kind** | A pool limit can cause connection failures. A log setting cannot |
| **Counterfactual** | 22 connections were needed. That fits the old limit of 50, but not the new limit of 10 |

The last test uses arithmetic when the evidence has numbers. Otherwise "worked before, failed after" counts as weaker support. A cause can also be identified without a change, when the evidence itself states it or demand is shown to have grown.

**Outcomes.** A cause is *identified*, *suspected*, *ambiguous*, known by *mechanism only*, or *undetermined*. Only "identified" can lead to a recommended change. A false alarm needs positive evidence that work was fine. Silence gives "insufficient evidence".

**Traces.** Each service is judged on its own time, without the time it waited for others, so a slow database is named and not its caller.

**Confidence.** Fixed points for seven criteria, shown in every package. HIGH for a cause needs 0.85, a passing counterfactual, no conflicts and two origins that are `VERIFIED_INDEPENDENT`. Two origins that are only recorded or declared are not enough. Nothing verifies independence yet, so a cause is graded MEDIUM at most. MEDIUM needs 0.60. The score is not a probability. Each origin is then removed in turn, and the package names any origin the answer depends on.

## 3. Investigation templates

Each of the nine failure classes in the brief is a YAML template in `reasoning/knowledge`. Together they describe 31 failure mechanisms. The engine code is the same for all of them.

| Field | Purpose |
| --- | --- |
| `evidence`, `metrics` | Which messages and readings show this mechanism |
| `triggers`, `relation` | Which changes can cause it, and whether to compare names or capacity |
| `remedy` | Which of nine kinds of recommendation applies |
| `checks`, `metric_after` | What the engineer checks before and after |
| `if_unresolved` | What happens if nobody acts |

A failure that fits no template is reported as unknown, with its evidence. A change can then be suspected but not confirmed.

## 4. Adding a failure class

Add one YAML file to `reasoning/knowledge`. No code changes. This is a complete class:

```yaml
domain: message_ordering
title: Message ordering
mechanisms:
  - id: events_out_of_order
    title: received events in the wrong order
    evidence: ['out.of.order event|sequence (?:gap|regression)']
    triggers: {terms: ['partition|ordering|message.?key'], relation: identifier}
    remedy: revert_change
    metric_after: out-of-order events
    checks: [Compare the partition key before and after the change.]
    if_unresolved: Later stages keep applying updates in the wrong order.
```

We tried it on a small incident where a partition key was changed. Without the file, the class was "Unknown" and the change was only suspected (LOW). With it, the class was "Message ordering" and the cause was identified (MEDIUM). Before keeping a new class, add labelled incidents to `evaluation` and run `python -m evaluation.run --check` to confirm that nothing else changed. A new *kind* of recommendation, beyond the existing nine, does need code.

## 5. Tools used

| Used by | Tools |
| --- | --- |
| The agent, on files | `list`, `stat` and `read_text`. No other operation is allowed |
| The agent, on live services | HTTP GET to a fixed list of addresses, and Prometheus queries |
| Backend | Python, FastAPI, Pydantic, PyYAML, SQLite |
| Dashboard | React, TypeScript, Vite, Tailwind CSS, React Flow |
| Setup and demo | Docker Compose, Prometheus, or one Python script |

**No AI model is used by default,** so the same input gives the same diagnosis, offline. Optionally, Claude (`claude-opus-5-6`) can choose the reading order from a closed list. It cannot name a cause or write a fix. We tested this with a stand-in client only. AI used to build the project is in the [usage declaration](USAGE_DECLARATION.md).

## 6. Guardrails

- **Nothing can be executed.** There is no executor in the code. An approval is a database record.
- **Secrets are masked at intake,** before analysis, storage or display.
- **Evidence is data.** Instructions found in logs or tickets are flagged, shown and never used as support. Past incidents give context, not proof.
- **Unsafe files are refused:** paths that escape the folder, links, encrypted entries, oversized files and decompression bombs.
- **Recommended values come from cited records** or arithmetic on them. Each recommendation has steps, risk, reach, pass and fail limits, and rollback.
- **Only signed-in approvers decide,** with a reason and the package's exact SHA-256. A changed, replaced or already decided package is refused. Decisions and refused attempts are chained by hash.
- **Sending back** starts a new round. The reviewer can ask a question or withdraw a source: "Without changes.json, the result changes from IDENTIFIED, MEDIUM to MECHANISM_ONLY, LOW." A live case keeps its earlier evidence, and asks first about the component that the question names. All rounds of a case share 25 reads.

## 7. Results

All incidents are synthetic and written by us. On 20 held-out incidents with three variants each, scored once:

| Verdict correct | Named causes that were right | Causes named, where one can be named | Abstained when no cause can be named |
| --- | --- | --- | --- |
| 60/60 | 27/27 | 27/39 | 21/21 |

Two earlier unseen sets scored worse: 22 of 28 and 15 of 18 named causes were right. Their misses led to general fixes. On the live demo platform, nine faults gave 8 of 9 right at first and 9 of 9 after a fix. All first scores are in [the results](../evaluation/RESULTS.md). These are scores of the version before the last changes. The current one has stricter evidence rules. Run again on the same sets, it still names no wrong cause but names fewer: 12 of 39 on the held-out set, all right.

## 8. Known limits

- **No production system has been connected,** so real incidents will be harder.
- **It misses causes.** The current engine does not name about two thirds of the nameable causes in the held-out set. We chose abstaining over guessing.
- **Everyday wording is hard.** On 27 outage summaries written by others, the failure type was right for 10 and wrong for 3.
- **Origins are recorded, not verified.** A hidden shared source can count twice.
- **Slow database lookups are covered narrowly.** Only changes to indexes, partitions, statistics or query plans are accepted as their cause. Another cause, such as less CPU or a disabled cache, is wrongly ruled out.
- **"Normal" comes from recent readings,** so a daily busy hour can look like an incident.
- **Confidence is not calibrated.** Masking matches patterns and can miss unusual formats.
- **The read limit binds.** In our live demo it stops at 20 reads with sources left, and lists them.
- **Small scale:** one computer, one process.

Next steps: real incidents, single sign-on, connectors for common monitoring tools, and a check for hidden shared origins.
