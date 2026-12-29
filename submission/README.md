# Submission

Every deliverable in the brief, and where it is.

| # | Deliverable | Where |
| --- | --- | --- |
| 1 | Working agentic framework | [Project README](../README.md). One command: `docker compose up --build` or `python start.py`. [Run it on any incident bundle](../README.md#investigate-your-own-incident) |
| 2 | Approval packages, JSON and readable | [All 89 packages](INDEX.md): 7 examples from the current engine, and all 82 practice and evaluation incidents from an earlier version |
| 3 | Design document, up to 4 pages | [PDF](DESIGN_DOCUMENT.pdf) · [Markdown](DESIGN_DOCUMENT.md) |
| 4 | Reasoning traces | One for each package, in [the same list](INDEX.md): tools called, evidence returned, hypotheses opened and closed |
| 5 | Live demo | Online: [corroborix.onrender.com](https://corroborix.onrender.com). With live detection: `python start.py --demo`. [Demo guide](../docs/DEMO_GUIDE.md) |
| 6 | Usage declaration | [USAGE_DECLARATION.md](USAGE_DECLARATION.md). Run-time tool-call and token totals are in [the list](INDEX.md) |

The practice and evaluation incidents are our own, and all are synthetic. Each has three random variants in the [evaluation](../evaluation/RESULTS.md). The packages here use the first.

**Last checked on 29 December 2026.** The 7 examples and their traces were regenerated with the current engine, and a test compares them with its output. The other 82 are from an earlier version and were kept.

`submission/build.py` wrote them. It cannot rebuild the held-out packages now, because the current engine refuses to open files that are marked as held out. The [Level 1 submission](level_1) is kept separately. `corroborix verify` checks packages in your own case store, so it does not recognise these copies.
