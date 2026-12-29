# Repository map

Where each responsibility lives. Paths in the code columns start at `backend/corroborix/`, and tests at `backend/tests/unit/`.

## Level 2: from signal to decision

`corroborix investigate`, the live monitor and the Cases pages use this path.

| Responsibility | Code | Main tests |
| --- | --- | --- |
| Agent loop and planner | `agent/loop.py`, `agent/planner.py`, `agent/model_planner.py` (optional, off by default) | `test_adaptive_loop.py`, `test_action_selection.py`, `test_casework.py`, `test_model_planner.py` |
| Safe reads, hypothesis history, stopping, timeline | `agent/collector.py`, `agent/ledger.py`, `agent/quality.py`, `agent/timeline.py` | `test_adaptive_loop.py`, `test_investigation_trace.py` |
| Anomaly detection | `live/monitor.py`, `reasoning/facts.py`, `reasoning/anomalies.py` | `test_detection_triage.py`, `test_metric_monitor.py`, `test_onset.py` |
| Evidence collection | `intake/`, `security/sanitize.py` | `test_casework.py`, `test_live_platform.py` |
| Evidence correlation | `topology/graph.py`, `reasoning/traces.py` | `test_traces.py` |
| Root-cause diagnosis | `reasoning/assess.py`, `reasoning/causal.py`, `reasoning/hypotheses.py`, `reasoning/wording.py` | `test_scenarios.py`, `test_causal_timing.py`, `test_two_causes.py` |
| Failure classes, as data | `reasoning/knowledge/*.yaml` | `test_scenarios.py` |
| Confidence, checks and stability | `reasoning/verify.py`, `reasoning/stability.py`, `independence.py` | `test_reasoning_report.py`, `test_history_and_independence.py` |
| Recommendation, risk, impact, validation and rollback | `remediation/build.py` | `test_reasoning_report.py`, `test_scenarios.py` |
| Approval package | `approval/package.py`, `approval/render.py` | `test_casework.py`, `test_examples.py` |
| Human approval gate | `approval/store.py`, `approval/accounts.py`, `api/review.py` | `test_accounts.py`, `test_review_api.py` |
| One path through all of it | `casework.py` | `test_casework.py` |

## Level 1: observe, detect, diagnose

The earlier engine, kept and still tested. The Overview, Investigation, Diagnosis and Evidence Integrity pages show its results. More in [backend/README.md](../backend/README.md).

| Responsibility | Code | Main tests |
| --- | --- | --- |
| Read-only access | `gateway/` | `test_gateway_readonly.py`, `test_live_http_gateway.py` |
| Detection rules | `detection/`, `live/polling.py`, `live/prometheus.py` | `test_detection.py`, `test_live_polling.py` |
| Investigation and competing hypotheses | `investigation/` | `test_investigation.py` |
| Diagnosis and confidence grade | `diagnosis/` | `test_diagnosis.py` |
| Stability of the diagnosis | `fragility/` | `test_fragility_*.py` |
| Live run and its demo service | `live/runner.py`, `live/demo_app.py`, `live/control.py` | `test_live_pipeline.py`, `test_live_demo_app.py` |
| Dashboard data | `dashboard/` | `test_dashboard_api.py` |
| Built and tested, but not used by the live run | `masking/`, `collapse/`, `ledger/`, `package/`, `schemas/` | `../spec/`, `test_hashing.py`, `test_keystore.py` |

## Shared, and outside the engine

| Part | Where |
| --- | --- |
| HTTP server and command line | `api/app.py`, `cli.py` |
| Configuration | `config/`, [`backend/examples`](../backend/examples), [`.env.example`](../.env.example) |
| Dependencies | [`backend/pyproject.toml`](../backend/pyproject.toml), `backend/uv.lock`, [`frontend/package.json`](../frontend/package.json) |
| Dashboard | [`frontend/src`](../frontend/src): `pages`, `components`, `services/api` |
| Demo platform | [`platform_demo`](../platform_demo) |
| Labelled incidents and scoring | [`evaluation`](../evaluation) |
| Sample incidents | [`examples/incidents`](../examples/incidents), [`backend/fixtures`](../backend/fixtures) |
| Containers and hosting | [`Dockerfile`](../Dockerfile), [`docker-compose.yml`](../docker-compose.yml), [`deploy`](../deploy), [`render.yaml`](../render.yaml) |
| Level 1 planning papers | [`backend/docs-level-1`](../backend/docs-level-1) |

## Why Level 1 and Level 2 are not in separate folders

They share the server, the configuration and the dashboard, and are installed as one package. Moving them would change every import and gain nothing, so this map separates them instead.

## Branches

| Branch | Purpose |
| --- | --- |
| `main` | The finished version. The online demo is built from it |
| `develop` | Where new work is combined and tested before it goes to `main` |

Earlier branches are kept as tags named `archive/<branch>`. The [branch record](BRANCH_HISTORY.md) lists what each one contained.
