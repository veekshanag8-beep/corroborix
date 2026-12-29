# Self-evaluation

27 December 2026. **We scored ourselves, so read this as a checklist with evidence, not as a judge's result.** "Before" is commit
`719ba0b`, the version in the [audit](ARCHITECTURE_AUDIT.md). A point is given only for something that ran and was checked.
All test incidents are simulated.

## Score

| Criterion | Weight | Before | Now | Why it changed | Evidence | What is still missing |
| --- | --- | --- | --- | --- | --- | --- |
| Problem understanding | 6 | 5.5 | 5.5 | Unchanged | [Design document](../submission/DESIGN_DOCUMENT.md) | No feedback from real operators |
| Incident detection | 8 | 6 | 7 | Finds intermittent faults, ignores blips, explains each signal | `test_scenarios.py`, `test_metric_monitor.py` | Daily patterns are not learned |
| Root cause analysis | 14 | 11 | 12 | Traces, own time, delay arithmetic. 0 wrong causes in the evaluation | `reasoning/traces.py`, `causal.py`, `evaluation/RESULTS.md` | 27 of 39 nameable causes on held-out incidents, no better than before |
| Agentic investigation | 9 | 6.5 | 7.5 | Six recorded stages, explanations compared | `agent/loop.py`, `hypotheses.py` | Reading order comes from rules. The Claude option was never run against the real service |
| Multi-agent workflow | 3 | 1.5 | 2 | Six responsibilities with separate outputs | `workflow` in each package | They are stages of one program, not independent agents |
| Observability | 5 | 2.5 | 4 | Logs, metrics and now traces, including OpenTelemetry JSON | `test_traces.py` | No direct connector to a tracing tool |
| Remediation | 10 | 8 | 8.5 | Blocked if verification fails | `remediation/build.py`, `verify.py` | Covers settings and rollbacks well, code fixes less so |
| Risk | 5 | 3 | 4.5 | Seven areas with likelihood and severity | `remediation/build.py` | Judged by rules, not by past outcomes |
| Impact | 5 | 3.5 | 4 | Observed and estimated are separate | `remediation/build.py` | No user counts or cost |
| Validation | 4 | 3 | 3.5 | Current value, pass and fail limits | Approval packages | A person must run it |
| Rollback | 4 | 3 | 3.5 | Known-good value and stated limits | Approval packages | Never practised on a real system |
| Human approval | 7 | 4.5 | 6.5 | Accounts, sessions and roles held by the server | `test_accounts.py`, `test_review_api.py` | No single sign-on, no second approver |
| Reliability | 5 | 4 | 4.5 | Retries, duplicates, bad input, repeated evidence | `test_scenarios.py` | One process. A stalled computer can open a slowdown case |
| Security | 4 | 3 | 3.5 | Password hashing, audit log, throttling | [SECURITY.md](SECURITY.md) | No outside review, no HTTPS of its own |
| Testing | 4 | 3.5 | 3.7 | 933 backend and 160 dashboard tests pass, 18 required scenarios | [TESTING.md](TESTING.md) | Only synthetic incidents |
| Scalability | 1 | 0.5 | 0.5 | Unchanged | | One computer, SQLite |
| Live demo | 4 | 3 | 3.5 | One command, about a minute, stops at the gate | `start.py --demo` | Not yet rehearsed on the presenting computer |
| Documentation | 2 | 1.5 | 1.8 | This folder, slides and a demo guide | `docs/` | |
| **Total** | **100** | **73.5** | **86** | | | |

## Evidence added to four labelled incidents

On 29 December 2026 the evidence of four visible incidents was completed. Their labels said what had happened, but their evidence did not show it, and the approved evidence rules do not
let the engine name a cause that is only likely. Labels, expected results, thresholds and the gate are unchanged.

| Incident | Set | Added |
| --- | --- | --- |
| `pubsub_backlog` | First look | Messages received and processed per minute, from the same monitoring as the queue |
| `currency_feed_values` | First look | Which service and period the empty change log covers, and the lineage of the service |
| `java_heap_after_config` | Second look | Heap in use, as the runtime reports it |
| `role_removed_from_reader` | Second look | The name of the bucket, in the refusal and in the access change |

**This makes the sets easier,** and the additions were chosen knowing what the engine asks for. Under the gate's count, the same engine went from 39 to 45 of 48 on first look and from 51 to 57 of 60 on second look.
That shows that labels and rules now agree. It does not show that the engine got better, and scores from before and after cannot be compared. Neither set is unseen.

**Still missed:** `firewall_rule`. A firewall change shortly before a connection timeout stays a suspicion, even if a record names the blocked address or the rule. The incident was left as it was.

## Why it is not 90

The missing points need things that code alone cannot supply: real incidents, an outside security review, operators' feedback, and
better results on incidents the engine has never seen. The held-out result did not improve in this round, and we do not claim that it did.

## Level 1 and Level 2

| Requirement | Where to see it |
| --- | --- |
| L1: detect abnormal signals | "Abnormal signals" on a case, or `anomalies` in a package |
| L1: investigate logs, metrics, traces, dependencies | "Investigation" and "Where the time goes" |
| L1: likely root cause with evidence | "Root cause", "Tests of the cause", "Explanations compared" |
| L2: specific remediation | "Recommendation" |
| L2: risk, impact, validation, rollback | The same card, and "Impact" |
| L2: human approval, no automatic action | "Your decision", then check that the setting did not change |

## Found while testing this version, and fixed

- A refused request (HTTP 429) made the service that answered look guilty. The caller is now held responsible.
- A few successful runs on old data hid a cause that the error itself quoted.
- One hiccup outweighed the slow database. Typical readings are now compared, not the worst one.
- A service's own small wobble was reported as damage from the slow database, which also raised the confidence.
- Spans that arrived late made a waiting service look slow by itself. Such traces are now left out.
- One blip just before a change made the change look too late.
- The same evidence, read a second later, counted as a new package.
