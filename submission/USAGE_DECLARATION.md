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

External services contacted at run time: none by default. The optional planner contacts the Anthropic API. The online demo at https://corroborix.onrender.com is hosted on Render (free plan). It uses no AI model.

Tool calls are reads of evidence sources, at most 20 per investigation and 25 for all rounds of a case together. Each package lists every read, and for live services the requests sent.

**Run-time totals** for the 89 packages in this folder: 318 tool calls, 0 model calls, 0 tokens. The breakdown is in [INDEX.md](INDEX.md). The [live case](live_demo/README.md) adds 25 tool calls in two rounds, 0 model calls and 0 tokens.

## AI used to build it

| Tool | Used for |
| --- | --- |
| Claude (Anthropic), through Claude Code | Level 1: joining the backend and dashboard, the dashboard API, tests, scripts, CI, packaging and documents |
| Claude (Anthropic) | Level 1: the dashboard theme |
| Claude Opus 5.6 (Anthropic), through Claude Code | Level 2: most of the code, tests, labelled incidents, demo platform, dashboard case pages, Docker files, documents (including the README and design document) and presentation slides |

**Development totals,** from the Claude Code logs of the Corroborix sessions on one team computer, 23 to 29 December 2026:

| Model | Model calls | Tool calls | Input tokens | Cache write tokens | Cache read tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- |
| `claude-opus-5-5` | 138 | 219 | 306 | 707,423 | 28,622,529 | 209,854 |
| `claude-opus-5-6` | 1,119 | 2,063 | 2,532 | 10,830,656 | 261,482,589 | 2,039,314 |
| **Total** | **1,257** | **2,282** | **2,838** | **11,538,079** | **290,105,118** | **2,249,168** |

Input tokens exclude cached text, which is counted in the cache columns. The totals were taken on 29 December at about 23:00 IST, before the last edits. They include reviews, comparisons and presentation slides made in the same sessions. They do not include work on other computers or on claude.ai. **So the Phase 3 and Phase 4 engine work of 28 and 29 December (stricter evidence rules, on-demand live retrieval, the investigation trace and the validation agent), also done with Claude Opus 5.6, is not in them.**

No AI tools other than Claude were used.

## Third-party software

| Part | Software |
| --- | --- |
| Backend | Python, FastAPI, Uvicorn, PyYAML, Pydantic, SQLite |
| Optional | Anthropic Python SDK |
| Backend development | pytest, HTTPX, Ruff, mypy, uv |
| Dashboard | React, React Router, React Flow, Recharts, Lucide, Tailwind CSS |
| Dashboard development | TypeScript, Vite, Vitest, Testing Library, jsdom |
| Demo | Prometheus, Docker, Render (hosting) |

Exact versions are in `backend/uv.lock` and `frontend/package-lock.json`.

## Data

All incidents and telemetry are synthetic: written for this repository or produced by its demo platform. No customer, company or personal data was used.

## Team

**Team name:** Cocobutter

| Member | Role | College | Year | Major |
| --- | --- | --- | --- | --- |
| Gandlaparthi Veekshana | Team leader | NMIT | 1st year | ECE |
| Mithal P Shetty | Member | RV | Final year | CSE |

**Confirmed by:** _needs to be confirmed again by the team leader._ Gandlaparthi Veekshana confirmed an earlier Level 2 version on 28 December 2026. After that, the AI-use wording was corrected, the totals were added and then updated on 29 December, and the online demo, the slides, the live retrieval and the live case were listed. The run-time totals of the regenerated packages were updated too.

The Level 1 version was confirmed by Gandlaparthi Veekshana on 24 December 2026.
