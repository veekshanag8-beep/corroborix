# Corroborix

**Corroborix doesn't just identify what might have failed. It investigates why, challenges its own conclusions, proves what the evidence supports, and knows when it cannot be certain.**

Built by Team Cocobutter for SHAASTRA 2027, IIT Madras: Self-Healing Platform (FedEx SMART Center), Level 2.

[Run it](#run-it) · [Example](#example) · [Benchmarks](#benchmarks) · [Limitations](#limitations) · [Design document](submission/DESIGN_DOCUMENT.md)

## Overview

Give Corroborix an incident: a folder, a ZIP, a JSON file, or a set of live services. It returns a verdict, the root cause with proof, the reach, a specific fix with validation and rollback steps, and a package for a human to approve, reject or send back.

It only reads. It has no code that can change an investigated system, even after approval.

## Problem

During an incident, dozens of alerts and log lines often repeat one observation. Tools that count them become confident without learning anything. Tools that blame the most recent change are often wrong. Tools that must always answer hide the cases where nobody can know yet.

## Architecture

```mermaid
flowchart LR
  subgraph Sources["Evidence, read only"]
    B["Folder, ZIP or JSON"]
    L["Live services and Prometheus (GET)"]
  end
  B --> IN["Intake: SHA-256, mask secrets,<br/>flag injected instructions"]
  L --> IN
  IN --> LOOP
  subgraph LOOP["Investigation, at most 20 reads"]
    P["Planner: what would<br/>change the answer?"] --> R["Read one source"] --> D["Diagnose"] --> C["Challenge: remove<br/>each origin"] --> P
  end
  LOOP --> PK["Approval package<br/>+ SHA-256"]
  PK --> H{"Human"}
  H -- "send back" --> LOOP
  H -- "approve or reject" --> DB[("SQLite decision log")]
```

| Part | Location |
| --- | --- |
| Intake, masking, injection checks | `backend/corroborix/intake`, `security` |
| Causal reasoning, and the nine failure classes as data | `backend/corroborix/reasoning`, `reasoning/knowledge/*.yaml` |
| Investigation loop and planners | `backend/corroborix/agent` |
| Dependency map and reach | `backend/corroborix/topology` |
| Recommendation, approval, reports | `backend/corroborix/remediation`, `approval` |
| Watching live services | `backend/corroborix/live/monitor.py`, `intake/live.py` |
| Dashboard | `frontend` |
| Demo platform that really fails | `platform_demo` (shares no code with the engine) |
| Labelled incidents and scoring | `evaluation` |

## What is different

- **A cause must pass four tests.** Did the change come first? Is it in the right place? Can it cause this kind of failure? Would it have failed anyway? Being recent is never enough.
- **It calculates the last one when it can.** "22 connections were needed. That fits the old limit of 50, but not the new limit of 10."
- **It counts origins, not records.** Fifteen log lines from one process are one witness.
- **It attacks its own answer.** Each origin is removed in turn and the diagnosis repeated. If the answer depends on one source, the package says which.
- **It can say no.** `CONFIRMED_INCIDENT`, `FALSE_ALARM` and `INSUFFICIENT_EVIDENCE` are separate verdicts. A confirmed failure can still have "the cause is not established".
- **A recommended value comes from the evidence** or from arithmetic on it. If there is none, it recommends read-only checks instead.

It covers all nine failure classes of the brief: data pipeline, data quality, schema, SQL, API or dependency, application defect, infrastructure or configuration, authentication or connectivity, and Google Cloud services. Anything else is reported as unknown.

## Run it

**With Docker** (needs only Docker):

```
docker compose up --build
```

**Without Docker** (needs Python 3.11 or newer, and Node.js 20 or newer for the dashboard):

```
python start.py
```

The first run installs what is missing. Then open:

- http://localhost:8000: Corroborix
- http://localhost:8200: the control page of the demo platform
- http://localhost:9090: Prometheus (Docker only)

After the first build nothing needs the internet. No API key is needed.

### Live demo

1. Open the control page and choose a fault, such as "Cut the connection pool". It changes a real setting, and the pipeline fails by itself.
2. Corroborix notices repeated failed runs, or a slowdown that lasts, and opens a case, usually within 10 to 20 seconds. Choose "Slow it down, nothing fails" to see the second kind.
3. Open the case. Check the cause, its tests and the reach, then approve, reject or send it back with a question.
4. Put the setting back on the control page. Corroborix cannot do that for you.

You can set any setting to any valid value, not only the listed faults.

## Example

Install the command line tool with `python start.py` or `pip install -e backend`, then:

```
corroborix investigate backend/fixtures/mvp_incident
corroborix investigate examples/incidents/two-hop-column-dropped.zip
corroborix cases
corroborix decide <case-id> --help
```

If the command is not found, use `backend/.venv/Scripts/python -m corroborix.cli` on Windows, or `backend/.venv/bin/python -m corroborix.cli` elsewhere.

Your own incident can use any mix of JSON, JSON Lines, YAML and log files. File names help but are not required.

## Sample output

> **Verdict:** confirmed incident. **Confidence:** HIGH.
>
> chg-1042 changed database.max_connections on orders-api from 50 to 10. As a result, orders-api ran out of database connections. Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10.
>
> **Ruled out:** chg-1039 (retry.max_attempts on notifications-worker). No known link to orders-api.
>
> **Recommendation:** set database.max_connections back from 10 to 50. 2 instances x 50 = 100, against a limit of 200 on orders-db.

Full output: [approval packages](submission/approval_packages) (JSON and readable) and [reasoning traces](submission/reasoning_traces), rebuilt by `python submission/build.py`.

## Benchmarks

On 20 synthetic incidents the engine had never seen (three variants each), scored once:

| Measure | Result |
| --- | --- |
| Verdict correct | 60/60 |
| Named causes that were right | 27/27 |
| Causes named, where one can be named | 27/39 |
| Abstained when no cause can be named | 21/21 |

We wrote these incidents ourselves, so real ones will be harder. [All results](evaluation/RESULTS.md), including earlier and worse first runs. Repeat them with `python -m evaluation.run`, using the backend's Python.

## Security and read-only design

- **No way to execute.** Live evidence is read with HTTP GET only. The approval store records decisions and starts nothing. In Docker, Corroborix is not on the network that can change the demo platform, and holds no token for it.
- **Masked first.** Passwords, keys, tokens, emails, phone numbers and card numbers are masked before analysis, storage or display. Pattern matching can miss unusual formats.
- **Evidence is data.** Text that tries to give instructions is flagged, shown to the reviewer and never used as support.
- **Safe intake.** ZIP path tricks, links, encrypted entries, oversized files and decompression bombs are refused. Unreadable files are listed.
- **Decisions are tied to one exact package.** A decision needs the package's SHA-256. A changed or already decided package is refused, and each decision record is chained to the one before.
- **Local by default.** There are no user accounts, so a reviewer's name is what they typed. Set `CORROBORIX_REVIEW_TOKEN` to require a shared token for uploads and decisions.

### Optional: let Claude plan

By default no AI model runs. With `CORROBORIX_PLANNER=claude`, a Claude model (`claude-opus-5-6`) chooses which source to read next, from a closed list. The rules still make the diagnosis. An invalid answer is discarded and the rules take over. It sees the current diagnosis, source names and open questions, but no raw records. The diagnosis can quote masked evidence, which then goes to Anthropic. This model requires 30-day data retention.

```
pip install -e "backend[model]"
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

This option was tested with a stand-in client only, never against the real service.

## Settings

All are optional. Docker reads them from `.env` (see `.env.example`).

| Variable | Default | Meaning |
| --- | --- | --- |
| `CORROBORIX_REVIEW_TOKEN` | none | Token needed to upload and decide |
| `CORROBORIX_CASES_DIR` | `runs/casework` | Where cases and decisions are kept |
| `CORROBORIX_LIVE_SOURCES` | none (`start.py` and Docker set it) | Live services to watch, as in `backend/examples/platform.yaml` |
| `CORROBORIX_PLANNER` | `rules` | `rules` or `claude` |
| `PROMETHEUS_URL` | none (Docker sets it) | Prometheus to read as well |

## Tests

```
cd backend
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m pytest -n 4
cd ../frontend
npm test
```

CI also scores the labelled incidents, builds the dashboard, starts the whole Docker stack, breaks it and checks the diagnosis.

## Limitations

- **Evidence is synthetic.** No production system has been connected.
- **It misses causes.** On unseen incidents it named about two thirds of the causes that could be named, and abstained on the rest.
- **Known patterns only.** Failure wording comes from rules. An unfamiliar error is reported as unknown with the evidence, not explained.
- **Plain language is hard for it.** On 27 outage summaries written by other people, it named the right failure type for 10 and a wrong one for 3. Machine-written errors work far better.
- **English text only**
- **Independence is recorded, not verified.** Two services that report the same upstream error count as two origins if the evidence does not say otherwise.
- **Confidence is not a probability** and has not been calibrated.
- **Live watching opens one case at a time.** A second fault that starts before the first is repaired needs "Investigate now". The exception is a slowdown that turns into a failure, which opens a new case.
- **"Normal" is learned from recent readings only.** A metric is compared with its own earlier values, so a busy hour that comes every day can look like an incident.
- **A metric alone rarely proves a cause.** A slowdown with no known pattern is reported with the affected component, and a recent change is at most suspected.
- **Two causes of the same kind in one component are listed as rivals,** not separated.
- **Reach depends on the dependency maps found.** If one is missing, the package says so.
- **The decision log detects edits but does not prevent them.** Someone with full access to the file could rebuild it.
- **One computer, one process, SQLite.** It is not built for many users or large log volumes. A capture of about 3,000 records takes about 6 seconds.

## Level 1

The Level 1 engine (threshold detection on Prometheus, hypothesis tests and stability analysis) is kept and still tested. Its dashboard pages show data when its own demo is running, through the PowerShell files in `scripts`. Its live runner does not mask logs. See [backend/README.md](backend/README.md) and [submission/level_1](submission/level_1).

## Technology

Python 3.11, FastAPI, Pydantic, PyYAML and SQLite. React, TypeScript, Vite, Tailwind CSS and React Flow. Prometheus and Docker Compose. Tools used to build it are in the [usage declaration](submission/USAGE_DECLARATION.md).

## Licence

[MIT](LICENSE)
