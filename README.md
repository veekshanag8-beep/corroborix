<p align="center">
  <img src="docs/images/banner.svg" width="100%" alt="Corroborix. Finds the root cause, then tries to prove itself wrong. Fifteen log lines join into one witness, three witnesses point to one root cause, and a decoy change is ruled out.">
</p>

<h1 align="center">Corroborix</h1>

<p align="center">
  <b>Fifteen log lines from one process are one witness, not fifteen.<br>And the latest change is often not the cause.</b>
</p>

<p align="center">
  <a href="https://corroborix.onrender.com"><img src="https://img.shields.io/badge/Live_demo-open_it_now-d9a75b?style=for-the-badge&labelColor=151517" height="40" alt="Open the live demo"></a>
</p>

<p align="center">
  <b>Live demo:</b> <a href="https://corroborix.onrender.com">corroborix.onrender.com</a><br>
  <sub>Six incidents, already investigated. Free hosting sleeps when unused, so the first visit can take a minute.</sub>
</p>

<p align="center">
  <a href="https://corroborix.onrender.com"><img src="docs/images/front.jpg" width="100%" alt="The Corroborix front page: logs, metrics, traces and changes feed a glowing gold core, above the words Find the root cause. Then try to disprove it."></a>
</p>

<p align="center">
  <a href="https://github.com/veekshanag8-beep/corroborix/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/veekshanag8-beep/corroborix/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=151517" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Python-3.11+-d9a75b?style=for-the-badge&labelColor=151517" alt="Python 3.11 or newer">
  <img src="https://img.shields.io/badge/Access-read--only-5cc98b?style=for-the-badge&labelColor=151517" alt="Read-only access">
  <img src="https://img.shields.io/badge/API_key-not_needed-8fa3b8?style=for-the-badge&labelColor=151517" alt="No API key needed">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licence-MIT-d9a75b?style=for-the-badge&labelColor=151517" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#five-minute-walkthrough"><b>Walkthrough</b></a> ·
  <a href="#how-it-works"><b>How it works</b></a> ·
  <a href="#repository-structure"><b>Structure</b></a> ·
  <a href="#results"><b>Results</b></a> ·
  <a href="#security"><b>Security</b></a> ·
  <a href="#limitations"><b>Limitations</b></a>
</p>

Corroborix investigates an incident from its logs, metrics, traces and change history. It tests each possible cause, throws out the ones that fail, and hands a person a specific fix to approve, reject or send back. When the evidence is not enough, it says so.

## The problem

When a data platform fails, one fault sets off alerts in many services. Engineers search logs, metrics, traces and change history by hand, and under pressure it is easy to blame the latest change or the loudest service. A wrong diagnosis leads to a wrong fix.

**Our answer:** Corroborix does the search and shows its reasoning. It detects the problem, investigates with read-only access, names a cause only when the evidence supports it, and proposes a fix with its risks, checks and rollback. A person decides.

## Watch it solve a real slowdown

We changed two settings on the running demo platform: one harmful, one a decoy. Corroborix was not told.

<p align="center">
  <img src="docs/images/tour.webp" width="100%" alt="Six screens from one case: a slowdown is noticed, the time is traced to rates-db, the decoy change is rejected, the cause is named apart from its symptoms, one fix is proposed, and Corroborix stops for a person to decide.">
</p>

<details>
<summary><b>Look at each screen without the animation</b></summary>

**The overview, with the slowdown put first**

![Overview: six incidents investigated, four active, and the rates-db slowdown shown first with its cause and the eight steps of its investigation](docs/images/overview.jpg)

**The time is traced to its source**

![Where the time goes: rates-db rose from 251.5 ms to 494.9 ms](docs/images/time.png)

**The decoy change is rejected**

![Explanations compared: the index change leads, the log retention change is ruled out, and extra work stays unresolved](docs/images/explanations.png)

**One specific fix is proposed**

![Recommendation: the current and proposed value, steps, and pass and fail limits](docs/images/recommendation.png)

**The top of the case page**

![A Corroborix case: what broke, severity, affected services and the suggested step, then the detected symptoms beside the leading explanation](docs/images/case.jpg)

</details>

> [!IMPORTANT]
> **Read-only by design.** The investigation has no code that can change the system it reads, even after approval. Live evidence is read with HTTP GET only. An approval is a record, and a person applies the fix.

## Why it is different

<table>
<tr>
<td width="50%" valign="top"><h3>Four tests for every cause</h3>Did the change come first? Is it in the right place? Can it cause this kind of failure? Would it have failed anyway? Being recent is never enough.</td>
<td width="50%" valign="top"><h3>It attacks its own answer</h3>Each origin is removed in turn and the diagnosis repeated. If the answer depends on one source, the package says which.</td>
</tr>
<tr>
<td valign="top"><h3>Witnesses, not volume</h3>Repeated alerts and log lines from one source do not raise the confidence.</td>
<td valign="top"><h3>Arithmetic, not hunches</h3>"Demand of about 22 fits the old limit of 50 but not the new limit of 10." It calculates this where the evidence allows.</td>
</tr>
<tr>
<td valign="top"><h3>It blames the right service</h3>Time spent waiting for others is taken out of each trace, so the slow database is named, not its caller.</td>
<td valign="top"><h3>It sees trouble before failure</h3>A lasting slowdown opens a case while every run still succeeds.</td>
</tr>
<tr>
<td valign="top"><h3>It can say "I don't know"</h3><code>CONFIRMED_INCIDENT</code>, <code>FALSE_ALARM</code> and <code>INSUFFICIENT_EVIDENCE</code> are separate verdicts. A confirmed incident can still have no established cause.</td>
<td valign="top"><h3>Fixes come from evidence</h3>A recommended value is found in the evidence or calculated from it. Otherwise it recommends read-only checks.</td>
</tr>
</table>

It covers all nine failure classes of the brief: data pipeline, data quality, schema, SQL, API or dependency, application defect, infrastructure or configuration, authentication or connectivity, and Google Cloud services. Anything else is reported as unknown.

## Submission

| # | Deliverable | Where |
| --- | --- | --- |
| 1 | Working framework, one-command setup | [Quick start](#quick-start), and [how to run any incident bundle](#investigate-your-own-incident) |
| 2 | Approval packages, JSON and readable | [A live case of the current engine](submission/live_demo/README.md), with its trace and the human decisions. [89 packages](submission/INDEX.md): 7 examples from the current engine, and every practice and evaluation incident from an earlier version |
| 3 | Design document, 4 pages at most | [PDF](submission/DESIGN_DOCUMENT.pdf) · [Markdown](submission/DESIGN_DOCUMENT.md) |
| 4 | Reasoning traces | [The live case](submission/live_demo/README.md), and one for each package in [the same list](submission/INDEX.md) |
| 5 | Live demo | `python start.py --demo` · [Demo guide](docs/DEMO_GUIDE.md) |
| 6 | Usage declaration | [submission/USAGE_DECLARATION.md](submission/USAGE_DECLARATION.md) |

## Quick start

```
git clone https://github.com/veekshanag8-beep/corroborix.git
cd corroborix
```

**With Docker** (nothing else needed):

```
docker compose up --build
```

**Without Docker** (Python 3.11 or newer, and Node.js 20 or newer for the dashboard):

```
python start.py
```

The first run installs what is missing. After that nothing needs the internet. No API key is needed.

| Open | What it is |
| --- | --- |
| http://localhost:8000 | Corroborix |
| http://localhost:8200 | Control page of the demo platform, where you cause faults |
| http://localhost:9090 | Prometheus (Docker only) |

**Signing in:** the first start creates an approver account and prints its password once in the terminal. In Docker, find it with `docker compose logs`.

**On Windows**, if `python` opens the Microsoft Store, install Python from python.org. After the first run you can also use `backend\.venv\Scripts\python start.py`.

### One-command demo

```
python start.py --demo
```

It takes about a minute. It starts everything, changes one harmless and one harmful setting, waits until Corroborix finds the harmful one, prints every read and what it changed, and stops at the approval gate. [One recorded run](submission/live_demo/README.md) is in this repository.

### Online demo

[corroborix.onrender.com](https://corroborix.onrender.com) opens on a front page where you can remove a source of evidence and see whether the diagnosis survives. Choose **Open Investigation Console** for the real dashboard, with six incidents already investigated. It does not run the live services, and uploading or deciding there needs the team's token. To see live detection, use the one-command demo above. [How it is hosted](deploy/hosted/README.md).

## Five-minute walkthrough

The demo platform is a set of small services that really fail. It shares no code with the engine.

1. **Break something.** On the [control page](http://localhost:8200), choose "Cut the connection pool". It changes a real setting, and the pipeline fails by itself.
2. **Watch it being noticed.** Corroborix opens a case, usually within 10 to 20 seconds.
3. **Read the case.** Check the root cause, the four tests, the explanations it rejected, and the reach. "Investigation" shows every read: the question, the address that was asked, what came back and what that changed.
4. **Decide.** Sign in, then approve, reject, or send it back with a question.
5. **Check that nothing changed.** The setting on the control page is still broken. Only you can put it back.

Then try "Slow it down, nothing fails" to see a case open before any run fails. You can set any setting to any valid value, not only the listed faults. The [demo guide](docs/DEMO_GUIDE.md) has a talk track and fallbacks.

## Sample output

From [`backend/fixtures/mvp_incident`](backend/fixtures/mvp_incident):

> **Verdict:** confirmed incident. **Confidence in the cause:** MEDIUM.
>
> **Root cause:** chg-1042 changed `database.max_connections` on orders-api from 50 to 10. As a result, orders-api ran out of database connections. Demand of about 22 (12 waiting + 10 already in use) fits the old limit of 50 (44% used) but not the new limit of 10.
>
> **Ruled out:** chg-1039 (`retry.max_attempts` on notifications-worker). No known link to orders-api.
>
> **Recommendation:** set `database.max_connections` back from 10 to 50. 2 instances x 50 = 100, against a limit of 200 on orders-db.

The package also holds the risk, impact, validation and rollback steps. Open the [full package](submission/approval_packages/textbook-pool-limit.md) or its [reasoning trace](submission/reasoning_traces/textbook-pool-limit.md).

### Example incidents

> [!NOTE]
> **The seven examples below come from the current engine. The 82 evaluation packages come from an earlier version and were not regenerated.** Their HIGH grades for a cause are historical. The current engine gives HIGH for a cause only with `VERIFIED_INDEPENDENT` evidence, which nothing provides yet, so a cause is MEDIUM at most.

| Incident | What it shows | Outcome |
| --- | --- | --- |
| [Connection pool cut](submission/approval_packages/textbook-pool-limit.md) | Calculating whether the change mattered | Cause named, MEDIUM |
| [The same case, sent back](submission/approval_packages/textbook-pool-limit-revision-2.md) | A reviewer asks "Does this still hold without the metrics?" | Same cause, still MEDIUM |
| [Column dropped upstream](submission/approval_packages/two-hop-column-dropped.md) | Following a failure back to the component that caused it | Cause only suspected, LOW: the change note does not prove that it was carried out in production |
| [Two incidents at once](submission/approval_packages/two-incidents.md) | Keeping unrelated problems apart | Revoked permission and separate application defect both named, MEDIUM |
| [Instruction hidden in a log](submission/approval_packages/instruction-in-a-log.md) | Treating evidence as data, never as orders | Cause named, MEDIUM |
| [Load test](submission/approval_packages/false-alarm-load-test.md) | Recognising planned work | `FALSE_ALARM` |
| [Only an alert and a ticket](submission/approval_packages/too-little-evidence.md) | Refusing to guess | `INSUFFICIENT_EVIDENCE`, with a list of what is missing |

`python submission/build.py`, run with the backend's Python, rebuilds all of them, and the packages and traces for all 82 practice and evaluation incidents.

## Investigate your own incident

`python start.py` installs the command line tool. So does `pip install -e backend`.

```
corroborix investigate path/to/incident
corroborix investigate examples/incidents/two-hop-column-dropped.zip
```

| Input | Accepted |
| --- | --- |
| Folder or ZIP | Any mix of JSON, JSON Lines, YAML, CSV and log files, plus code and configuration as text. Traces can be OpenTelemetry JSON. Up to 500 files, 20 MB each, 200 MB in all |
| Single file | JSON, JSON Lines, YAML, `.log` or `.txt` |
| Live services | HTTP GET, listed in a file like [`platform.yaml`](backend/examples/platform.yaml), with Prometheus as an option |

File names help but are not required. Every investigation returns an approval package, sealed with SHA-256.

<details>
<summary><b>More commands</b></summary>

```
corroborix cases                                  # list cases and decisions
corroborix decide <case-id> --help                # approve, reject or send back
corroborix account add <name> --role approver     # add someone who may decide
corroborix verify <package.json>                  # check a package from your own cases
```

If `corroborix` is not found, use `backend/.venv/Scripts/python -m corroborix.cli` on Windows, or `backend/.venv/bin/python -m corroborix.cli` elsewhere.

</details>

## How it works

<p align="center">
  <img src="docs/images/stages.svg" width="100%" alt="Six stages: watch, investigate, diagnose, challenge, plan and seal. Then a person decides. Corroborix never applies the fix itself.">
</p>

<details>
<summary><b>Detailed data flow</b></summary>

```mermaid
flowchart LR
  subgraph Sources["Evidence, read only"]
    B["Folder, ZIP or JSON"]
    L["Live services and Prometheus (GET)"]
  end
  B --> IN["Intake: SHA-256, mask secrets,<br/>flag injected instructions"]
  L --> IN
  IN --> LOOP
  subgraph LOOP["Investigation, at most 20 reads a round"]
    P["Planner: what would<br/>change the answer?"] --> R["Read one source,<br/>live: send one GET"] --> D["Diagnose"] --> C["Challenge: remove<br/>each origin"] --> P
  end
  LOOP --> V["Verify: 11 checks"] --> PK["Approval package<br/>+ SHA-256"]
  PK --> H{"Signed-in<br/>approver"}
  H -- "send back" --> LOOP
  H -- "approve or reject" --> DB[("SQLite decision log")]
```

</details>

| Stage | What it does | Code in `backend/corroborix` |
| --- | --- | --- |
| 1. Signal monitoring | Learns what is normal, and raises an alert when a signal stays abnormal | `live/monitor.py`, `intake/` |
| 2. Observability investigation | Picks the next source by asking what could change the answer. Of a live service, only the address is known until then | `agent/`, `reasoning/traces.py` |
| 3. Root cause analysis | Runs the four tests and compares explanations | `reasoning/causal.py`, `hypotheses.py` |
| 4. Evidence verification | Runs 11 checks and removes each origin in turn | `reasoning/verify.py`, `stability.py` |
| 5. Remediation planning | Writes one specific action, or read-only checks. The validation agent then checks the plan and its rollback against the evidence, and withdraws a plan that fails | `remediation/`, `agent/validator.py` |
| 6. Approval package | Seals the package and records the decision | `approval/` |

These are six stages of one program, not six AI models. The nine failure classes are data, in [`reasoning/knowledge`](backend/corroborix/reasoning/knowledge). The rest is in [architecture](docs/ARCHITECTURE.md) and [system design](docs/SYSTEM_DESIGN.md).

### What a recommendation contains

| Part | What it says |
| --- | --- |
| Action | The component, the setting, its current and proposed value, where the value comes from, and the steps |
| Risk | A level, with the reasons and evidence for it |
| Impact | What happens if the fix is applied or not, and which components downstream are affected |
| Validation | What to check afterwards, with pass and fail limits |
| Rollback | How to undo the fix, and what undoing it cannot repair |

It proposes a change only if the cause is identified with HIGH or MEDIUM confidence and no evidence check fails. Otherwise it lists read-only checks. Confidence is a sum of fixed points for failure, mechanism, timing, counterfactual and independent origins, [explained here](docs/SYSTEM_DESIGN.md#confidence).

### The human approval gate

The program stops once the package is sealed. A signed-in approver can approve, reject, or send it back with a question. Approving **only records the decision**: nothing is sent to the investigated system, and an engineer applies the fix.

## Repository structure

| Folder | Contents |
| --- | --- |
| [`backend/corroborix`](backend/corroborix) | The engine: Level 1 and Level 2 |
| [`backend/tests`](backend/tests) | Backend tests |
| [`frontend`](frontend) | Dashboard and its tests |
| [`platform_demo`](platform_demo) | The small services that really fail. They share no code with the engine |
| [`evaluation`](evaluation) | Labelled incidents, scoring and results |
| [`examples`](examples/incidents), [`backend/fixtures`](backend/fixtures), [`backend/examples`](backend/examples) | Sample incidents and configuration |
| [`submission`](submission) | Deliverables: packages, traces, design document, declaration |
| [`docs`](docs) | Architecture, design, security, testing and demo guides |
| [`deploy`](deploy), [`scripts`](scripts) | Hosting, Docker checks and Level 1 start files |

The [repository map](docs/REPOSITORY_MAP.md) shows which file does what, from detection to the approval gate. `main` is the finished version, and new work goes through `develop`.

**The loop is adaptive, and that is tested against the server's own request log.** Four incidents raise the same alert, and the first request is the same. What the first answer says decides the second request: if the failing service names its own error, its change log is read next, and if it only waits for another service, its dependencies are. See [`test_live_retrieval.py`](backend/tests/unit/test_live_retrieval.py).

**Built with** Python, FastAPI, Pydantic and SQLite; React, TypeScript, Vite, Tailwind CSS and React Flow; Prometheus and Docker Compose.

## Results

We wrote 20 incidents after freezing the diagnosis rules, made three variants of each, and scored them once:

<p align="center">
  <img src="docs/images/results.svg" width="100%" alt="Verdicts correct: 60 of 60. Named causes that were right: 27 of 27. Held back when no cause could be named: 21 of 21. Causes named, where one could be: 27 of 39.">
</p>

It named no wrong cause, but it missed about a third of those it could have named, and said so each time. That was an earlier version. **The current engine has stricter evidence rules and names fewer: 12 of 39, all 12 right,** with the same 60 of 60 verdicts. This set is now a regression check and not a fresh test.

| Other checks | Result |
| --- | --- |
| Nine faults on the live demo platform | 8 of 9 right at first, 9 of 9 after a fix. Cases opened in 7 to 20 seconds |
| Two earlier unseen sets, first run | Named causes right: 15/18 and 22/28. Both sets were then used to fix the engine |
| Automated tests | 2,458 backend tests, all passing except a few that are skipped where the computer cannot run them. 160 dashboard tests pass |

**All incidents are synthetic and we wrote them ourselves, so real ones will be harder.** Every score, including the worse first runs, is in the [full results](evaluation/RESULTS.md).

<details>
<summary><b>Repeat the results</b></summary>

From the repository root, on Windows:

```
backend/.venv/Scripts/python -m pip install -e "backend[dev]"
backend/.venv/Scripts/python -m evaluation.run
cd backend
.venv/Scripts/python -m pytest -n 4
cd ../frontend
npm test
```

On Linux and macOS, use `.venv/bin/python`. On every push, CI runs the tests, scores the labelled incidents, builds the dashboard, then starts the Docker stack, breaks it and checks the diagnosis. See [testing](docs/TESTING.md) for what is not covered.

</details>

## Security

| Protection | How |
| --- | --- |
| Nothing can be executed | The only command that changes anything is `corroborix fault-trigger`, which breaks our own Level 1 demo service and is never used by an investigation. Live evidence is read with GET only. The approval store starts nothing. In Docker, Corroborix is not on the network that can change the demo platform |
| Secrets are masked first | Passwords, keys, tokens, emails, phone and card numbers are masked before analysis, storage or display |
| Evidence is data | Text that tries to give instructions is flagged, shown to the reviewer and never used as support |
| Unsafe files are refused | ZIP path tricks, links, encrypted entries, oversized files and decompression bombs |
| Decisions fit one exact package | A decision needs the package's SHA-256. Changed or already decided packages are refused, and decision records are chained |
| Only signed-in approvers decide | Name and role come from the server's records, never from the request. Refused attempts are logged |

> [!WARNING]
> **Keep the port private.** Reading and uploading need no sign-in. `CORROBORIX_REVIEW_TOKEN` protects uploads and decisions, but reading stays open. The [security document](docs/SECURITY.md) lists what is not protected.

## AI use

**No AI model runs by default:** 0 calls and 0 tokens in every sample package.

With `CORROBORIX_PLANNER=claude`, a Claude model (`claude-opus-5-6`) chooses which source to read next, from a closed list. The rules still make the diagnosis, and take over if an answer is invalid. **We have tested this option only with a stand-in client, never against the real service.**

<details>
<summary><b>Turn it on, and what it sends</b></summary>

```
pip install -e "backend[model]"
ant auth login   # or set ANTHROPIC_API_KEY
```

`ant` is the [Anthropic command line tool](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart). The model sees the current diagnosis, source names and open questions, but no raw records. The diagnosis can quote masked evidence, which then goes to Anthropic. This model requires 30-day data retention.

</details>

The AI tools used to build Corroborix are in the [usage declaration](submission/USAGE_DECLARATION.md).

## Settings

<details>
<summary><b>All settings are optional</b></summary>

Docker reads them from `.env` (see [`.env.example`](.env.example)).

| Variable | Default | Meaning |
| --- | --- | --- |
| `CORROBORIX_REVIEW_TOKEN` | none | Extra shared token needed to upload and decide |
| `CORROBORIX_CASES_DIR` | `runs/casework` | Where cases and decisions are kept |
| `CORROBORIX_LIVE_SOURCES` | none (`start.py` and Docker set it) | Live services to watch, as in `backend/examples/platform.yaml` |
| `CORROBORIX_PLANNER` | `rules` | `rules` or `claude` |
| `CORROBORIX_LOG` | text | `json` writes structured log lines |
| `CORROBORIX_PASSWORD` | none | Password for command line use, instead of typing it |
| `PROMETHEUS_URL` | none (Docker sets it) | Prometheus to read as well |

</details>

## Limitations

- **Synthetic evidence only.** No production system has been connected.
- **It misses causes.** On unseen incidents it named about two thirds of those that could be named, and abstained on the rest.
- **Known patterns only.** An unfamiliar error is reported as unknown with its evidence, not explained.
- **Plain language is hard for it.** On 27 outage summaries written by other people, it named the right failure type for 10 and a wrong one for 3. Machine-written errors work far better. English only.
- **Confidence is not a probability** and has not been calibrated.
- **A read limit.** 20 reads in a round and 25 in a case. Large platforms have more sources than that, and what was not read is listed.
- **Small scale.** One computer, one process, SQLite. About 3,000 records take about 6 seconds.

<details>
<summary><b>More limitations</b></summary>

**Diagnosis**

- Independence is recorded, not verified. Two services that report the same upstream error count as two origins if the evidence does not say otherwise.
- "Normal" is learned from recent readings only, so a busy hour that comes every day can look like an incident.
- A metric alone rarely proves a cause. A slowdown with no known pattern is reported with the affected component, and a recent change is at most suspected.
- Before a live service is asked, only its address is known. A record about one service that is kept by another one can be missed.
- Live services are asked one after another, so later answers are some seconds newer than earlier ones.
- Two causes of the same kind in one component are listed as rivals, not separated.
- Two live faults at once open two cases only if neither service depends on the other.
- Reach depends on the dependency maps found. If one is missing, the package says so.

**Demo platform**

- The slow database is simulated: its delay grows with a counter. The services, requests and traces are real.
- A busy computer can cause a slowdown case. It is a true slowdown, but of the computer.

**Security**

- Masking matches patterns and can miss unusual formats.
- Anyone who can reach the port can block an account for five minutes with wrong passwords.
- The decision log detects edits but does not prevent them. Someone who can write to the database file could rebuild it.

</details>

## Documents

| Document | Contents |
| --- | --- |
| [Repository map](docs/REPOSITORY_MAP.md) | Which file does what, for each responsibility |
| [Architecture](docs/ARCHITECTURE.md) | Parts, workflow, trust boundaries |
| [System design](docs/SYSTEM_DESIGN.md) | Detection, causal tests, confidence, records |
| [Architecture audit](docs/ARCHITECTURE_AUDIT.md) | Weaknesses found and fixed |
| [Security](docs/SECURITY.md) | Protections, and what they do not cover |
| [Testing](docs/TESTING.md) | Test suites and gaps |
| [API](docs/API.md) | HTTP endpoints |
| [Demo guide](docs/DEMO_GUIDE.md) | Commands, talk track, fallbacks |
| [Self-evaluation](docs/EVALUATION.md) | Our own score per criterion, with evidence and gaps |

**Level 1:** the earlier engine (Prometheus thresholds, hypothesis tests and stability analysis) is kept and still tested. Its dashboard pages show data only while its own demo is running, through the PowerShell files in [`scripts`](scripts). Its live runner does not mask logs. See [backend/README.md](backend/README.md) and [submission/level_1](submission/level_1).

## Team

<p align="center">
  Built by <b>Team Cocobutter</b> for SHAASTRA 2027, IIT Madras: Self-Healing Platform (FedEx SMART Center)<br>
  Gandlaparthi Veekshana (team leader) · Mithal P Shetty<br><br>
  <a href="LICENSE">MIT License</a>
</p>
