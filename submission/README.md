# Submission

Every deliverable in the brief, and where it is.

| # | Deliverable | Where |
| --- | --- | --- |
| 1 | Working agentic framework | [Project README](../README.md). One command: `docker compose up --build` or `python start.py`. [Run it on any incident bundle](../README.md#investigate-your-own-incident) |
| 2 | Approval packages, JSON and readable | [All 89 packages](INDEX.md): 7 examples and all 82 practice and evaluation incidents |
| 3 | Design document, up to 4 pages | [PDF](DESIGN_DOCUMENT.pdf) · [Markdown](DESIGN_DOCUMENT.md) |
| 4 | Reasoning traces | One for each package, in [the same list](INDEX.md): tools called, evidence returned, hypotheses opened and closed |
| 5 | Live demo | Online: [corroborix.onrender.com](https://corroborix.onrender.com). With live detection: `python start.py --demo`. [Demo guide](../docs/DEMO_GUIDE.md) |
| 6 | Usage declaration | [USAGE_DECLARATION.md](USAGE_DECLARATION.md). Run-time tool-call and token totals are in [the list](INDEX.md) |

The practice and evaluation incidents are our own, and all are synthetic. Each has three random variants in the [evaluation](../evaluation/RESULTS.md). The packages here use the first.

**Last checked on 29 December 2026.** All packages and traces were rebuilt from the current code. Verdicts, causes and recommendations were unchanged. The two connection pool packages were replaced, because their file fingerprints came from a copy with Windows line endings. The other 87 were kept.

Rebuild the packages and traces with `python submission/build.py`, using the backend's Python. The [Level 1 submission](level_1) is kept separately. `corroborix verify` checks packages in your own case store, so it does not recognise these copies.
