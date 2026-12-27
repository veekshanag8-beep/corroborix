# Evaluation results

Run `python -m evaluation.run` from the repository root to repeat these numbers. All incidents are synthetic and were written by the same people (and AI assistant) who wrote the engine, so real incidents will be harder.

## How it stays honest

- The engine receives only a folder path. Labels stay in the scoring process.
- Component names, times and many values are random, with three variants of each scenario.
- No scenario name appears in the engine's source. A test checks this.
- First scores are kept, even where later changes improved them.

## First-look set: first run

The 16 first-look scenarios were written in one sitting and scored **before** the engine was changed for them.

| Measure | First run | After fixes |
| --- | --- | --- |
| Verdict correct | 42/48 | 48/48 |
| Root cause correct, where one can be named | 15/36 | 36/36 |
| Claimed causes that were right | 15/18 | 36/36 |
| Wrong causes claimed | 3 | 0 |
| Failure domain correct | 30/42 | 42/42 |
| Abstained when it should | 12/12 | 12/12 |
| False alarms called incidents | 0/6 | 0/6 |

The second column is **not** a measure of unseen performance: the engine was improved after seeing these misses. The fixes were general (for example reading "5.6 GB of 5.5 GB used", or treating an alerted metric as important whatever its name).
