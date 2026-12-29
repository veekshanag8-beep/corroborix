# Architecture

Corroborix reads evidence, works out what failed and why, and writes a package for a person to decide on.
It has no code that changes an investigated system. How each part decides is in [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md).

## Whole system

```mermaid
flowchart TB
  subgraph Watched["Investigated systems"]
    S["Services<br/>logs, runs, metrics, traces,<br/>settings, changes, dependencies"]
    PR["Prometheus"]
  end
  F["Folder, ZIP or JSON"]
  S -- "GET only" --> GW["Read-only gateway<br/>closed list of addresses"]
  PR -- "GET only" --> GW
  GW --> MON["Monitor<br/>detects, then raises an alert"]
  MON --> IN["Intake<br/>hash, mask, flag, parse"]
  F --> IN
  IN --> LOOP["Investigation loop<br/>chooses one source, reads it,<br/>diagnoses again, at most 20 reads"]
  LOOP <--> RE["Reasoning<br/>baselines, spans, causal tests, stability"]
  RE --> VE["Verification<br/>11 checks"]
  VE --> REM["Recommendation<br/>risk, impact, validation, rollback"]
  REM --> PK["Approval package<br/>SHA-256"]
  PK --> DB[("SQLite<br/>packages, decisions, audit<br/>append-only")]
  DB --> UI["Dashboard, API and command line"]
  UI --> P{"Signed-in approver"}
  P -- "approve or reject" --> DB
  P -- "send back" --> LOOP
  P -. "an engineer applies the change,<br/>outside Corroborix" .-> S
```

## The six responsibilities

They are stages of one program, not six AI models. Each stage has its own input, output and record in the package (`workflow`).

| Responsibility | Code | Produces |
| --- | --- | --- |
| 1. Signal monitoring | `live/monitor.py`, `intake/live.py`, `reasoning/facts.py` | An alert, the addresses that may be asked, and one record per abnormal signal |
| 2. Observability investigation | `agent/`, `reasoning/traces.py` | Which source was read, why, what it changed, and why reading ended |
| 3. Root cause analysis | `reasoning/assess.py`, `causal.py`, `hypotheses.py` | Explanations compared, with evidence for and against |
| 4. Evidence verification | `reasoning/verify.py`, `stability.py`, `independence.py` | 11 checks, and what happens if one origin is removed |
| 5. Remediation planning | `remediation/build.py` | One specific action, or read-only checks |
| 6. Approval package | `approval/package.py`, `store.py`, `accounts.py` | A sealed package, then a recorded decision |

By default no AI model is called. A Claude model can choose the reading order in stage 2. It cannot name a cause or write a fix.

## One incident, step by step

```mermaid
sequenceDiagram
  participant S as Services
  participant M as Monitor
  participant E as Engine
  participant D as SQLite
  participant H as Approver
  loop every 2 s
    M->>S: GET runs, metrics
  end
  Note over M: a signal stays abnormal
  M->>S: GET every source once
  M->>E: alert and allowed addresses
  loop until nothing unread matters, or 20 reads
    E->>E: ask the weakest open question, read one source (live: one GET), diagnose again
  end
  E->>E: verify, plan, seal
  E->>D: store package
  Note over E: STOP. Nothing runs after this.
  H->>D: sign in
  H->>D: approve, reject or send back this SHA-256
```

## Trust boundaries

| Boundary | What crosses it | Control |
| --- | --- | --- |
| Investigated system → Corroborix | Evidence | GET only, fixed address list, size and time limits, masking |
| File → Corroborix | Evidence | Path, link, size and ratio checks before anything is read |
| Evidence → reasoning | Records | Text that gives instructions is flagged and can never support a claim |
| Person → decision log | A decision | Session, role from the server's records, exact package hash |
| Corroborix → investigated system | **Nothing** | There is no such path. A test counts the request methods |

## Two engines

The Level 1 engine (`detection`, `investigation`, `diagnosis`, `fragility`) reads Prometheus with fixed thresholds
and is kept and tested. The Level 2 engine is the path above and also covers the Level 1 requirements. They do not share code paths.

## Deployment

One process and one SQLite file. `docker compose up --build` starts Corroborix, the six demo services, their control page and
Prometheus. In Docker, Corroborix is not on the network that can change the demo platform.
