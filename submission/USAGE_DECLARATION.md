# Usage declaration

This file declares the AI tools and third-party software used for Corroborix.

## AI in the software

By default Corroborix uses no AI model. Every package states the model used, calls and tokens. For all packages in this folder: no model, 0 calls, 0 tokens.

| Optional planner | Value |
| --- | --- |
| Model | `claude-opus-5-6` (Anthropic) |
| Job | Choose which source to read next, from a closed list |
| Turned on by | `CORROBORIX_PLANNER=claude`. Off by default. |
| Settings | Low effort, at most 2,000 output tokens a call. The prompt is in `backend/corroborix/agent/model_planner.py`. |
| Real calls so far | None. It was tested with a stand-in client. |

External services contacted at run time: none by default.

Tool calls are reads of evidence sources, at most 20 per investigation (25 after a send-back). Each package lists every read.

## AI used to build it

| Tool | Used for |
| --- | --- |
| Claude (Anthropic), through Claude Code | Level 1: joining the backend and dashboard, the dashboard API, tests, scripts, CI, packaging and documents |
| Claude (Anthropic) | Level 1: the dashboard theme |
| Claude Opus 5.6 (Anthropic), through Claude Code | Level 2: most of the code, tests, labelled incidents, demo platform, dashboard case pages, Docker files and documents |

Development token totals are not recorded in this repository. The team should add them from its own account if the rules require them.

No AI tools other than Claude were used.

## Third-party software

| Part | Software |
| --- | --- |
| Backend | Python, FastAPI, Uvicorn, PyYAML, Pydantic, SQLite |
| Optional | Anthropic Python SDK |
| Backend development | pytest, HTTPX, Ruff, mypy, uv |
| Dashboard | React, React Router, React Flow, Recharts, Lucide, Tailwind CSS |
| Dashboard development | TypeScript, Vite, Vitest, Testing Library, jsdom |
| Demo | Prometheus, Docker |

Exact versions are in `backend/uv.lock` and `frontend/package-lock.json`.

## Data

All incidents and telemetry are synthetic: written for this repository or produced by its demo platform. No customer, company or personal data was used.

## Team

**Team name:** Cocobutter

| Member | Role | College | Year | Major |
| --- | --- | --- | --- | --- |
| Gandlaparthi Veekshana | Team leader | NMIT | 1st year | ECE |
| Mithal P Shetty | Member | RV | Final year | CSE |

**Confirmed by:** _not yet confirmed for Level 2. The team leader must read this version and sign it here._

The Level 1 version was confirmed by Gandlaparthi Veekshana on 24 December 2026.
