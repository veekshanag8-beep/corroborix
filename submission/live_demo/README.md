# A recorded live case

One run of `python start.py --demo` with the current engine, from the abnormal signal to the decision. The files are copied from its case folder, unchanged.
A new run gives other times, change IDs and hashes.

| File | What it is |
| --- | --- |
| [terminal.txt](terminal.txt) | What the command printed |
| [rev-1](rev-1/approval_package.md), [rev-2](rev-2/approval_package.md) | The two approval packages, also as JSON, each with its trace and decision |

**What was broken:** `rates-db.index_new_rows` was switched off, and a harmless log setting was changed to mislead. Corroborix was not told.

**What it concluded:** CHG-d0ec45b0 changed rates-db.index_new_rows on rates-db from True to False. As a result, rates-db took longer to answer the same lookups. rates-db was in its normal range before the change and left it afterwards. The cause is identified, with MEDIUM confidence. It is not HIGH, because every record comes from one origin.

**The plan** was checked by the validation agent before the package was sealed: 9 of 9 checks passed. The checks are in the package under "Check of the plan".

**The decisions** were made in the dashboard, as a test of the workflow, with the approver account that the program creates. They are not a review by an engineer. Revision 1 was sent back with a question, and revision 2 was approved. The harmful setting was still in place afterwards: nothing was executed.

## Revision 1: 20 tool calls, 19 GET requests

The first call reads the alert, which the monitor had written down. All others are requests to a running service. The first answers decide what comes next: the metrics show that charge-pricing is slow, so its traces are asked for. They show that it waits for rates-db, so the changes to rates-db are asked for.

| # | Question | Tool and source | Effect | Hypotheses |
| --- | --- | --- | --- | --- |
| 1 | What was reported as abnormal? | `read_alert` `alert.json` | No change to the verdict. |  |
| 2 | Did charge-pricing actually fail? | `read_metrics` `charge-pricing/metrics.json` | Verdict moved from INSUFFICIENT_EVIDENCE to CONFIRMED_INCIDENT. | E1 new, unresolved |
| 3 | Is charge-pricing slow itself, or waiting for something it calls? | `read_traces` `charge-pricing/traces.json` | The leading explanation changed. | E2 new, unresolved, E1 unresolved to withdrawn |
| 4 | What set off the failure in rates-db? | `read_changes` `charge-pricing/changes.json` | Found what set off the failure. | E3 new, selected, E4 new, rejected |
| 5 | Would it have failed without this change? | `read_runs` `charge-pricing/runs.json` | Consistent with the explanation; no change to its grade. |  |
| 6 | Would it have failed without this change? | `read_config` `charge-pricing/config.json` | Consistent with the explanation; no change to its grade. |  |
| 7 | Would it have failed without this change? | `read_logs` `charge-pricing/logs.json` | Consistent with the explanation; no change to its grade. |  |
| 8 | What depends on the failing component? | `read_dependencies` `charge-pricing/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 9 | Could an unread source hold a rival cause or contradict this? | `read_changes` `shipment-transform/changes.json` | Consistent with the explanation; no change to its grade. |  |
| 10 | What else depends on it, directly or further down? | `read_dependencies` `carrier-feed/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 11 | What else depends on it, directly or further down? | `read_dependencies` `ops-dashboard/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 12 | What else depends on it, directly or further down? | `read_dependencies` `revenue-warehouse/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 13 | What else depends on it, directly or further down? | `read_dependencies` `shipment-ingest/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 14 | What else depends on it, directly or further down? | `read_dependencies` `shipment-transform/dependencies.json` | Consistent with the explanation; no change to its grade. |  |
| 15 | Could an unread source hold a rival cause or contradict this? | `read_changes` `carrier-feed/changes.json` | Consistent with the explanation; no change to its grade. |  |
| 16 | Could an unread source hold a rival cause or contradict this? | `read_changes` `shipment-ingest/changes.json` | Consistent with the explanation; no change to its grade. |  |
| 17 | Some calls name a caller that was not retrieved. Who made them? | `read_traces` `ops-dashboard/traces.json` | Consistent with the explanation; no change to its grade. |  |
| 18 | Some calls name a caller that was not retrieved. Who made them? | `read_traces` `revenue-warehouse/traces.json` | Consistent with the explanation; no change to its grade. |  |
| 19 | Does anything else about the components involved contradict this? | `read_logs` `carrier-feed/logs.json` | Consistent with the explanation; no change to its grade. |  |
| 20 | Does anything else about the components involved contradict this? | `read_logs` `shipment-ingest/logs.json` | Consistent with the explanation; no change to its grade. |  |

The read budget of 20 was used up.

## Revision 2: 5 more tool calls, 5 GET requests

The reviewer asked: "Do the metrics of revenue-warehouse show the same slowdown?" The evidence of 20 sources was kept and not asked for again.

| # | Question | Tool and source | Effect | Hypotheses |
| --- | --- | --- | --- | --- |
| 1 | Do the metrics of revenue-warehouse show the same slowdown? | `read_metrics` `revenue-warehouse/metrics.json` | Consistent with the explanation; no change to its grade. |  |
| 2 | Does anything else about the components involved contradict this? | `read_logs` `shipment-transform/logs.json` | Consistent with the explanation; no change to its grade. |  |
| 3 | Does anything else about the components involved contradict this? | `read_runs` `carrier-feed/runs.json` | Consistent with the explanation; no change to its grade. |  |
| 4 | Does anything else about the components involved contradict this? | `read_runs` `shipment-ingest/runs.json` | Consistent with the explanation; no change to its grade. |  |
| 5 | Does anything else about the components involved contradict this? | `read_runs` `shipment-transform/runs.json` | Consistent with the explanation; no change to its grade. |  |

The read budget of 25 was used up: 20 read(s) in earlier rounds and 5 in this one.

## Screens

![The case page](images/case.webp)
![The trace: each question, its tool, the request and what it changed](images/trace.webp)
![Who else is affected](images/impact.webp)
![The check of the plan](images/plan-check.webp)
![Revision 2, approved](images/approved.webp)
