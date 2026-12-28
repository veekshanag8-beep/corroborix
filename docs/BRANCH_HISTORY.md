# Branch record

On 28 December 2026 the project's branches were reduced to `main` and `develop`. Nothing was discarded: every commit of every earlier branch is in `main`, and each branch tip also has a permanent tag.

| Earlier branch | Contribution | Own commits | Reached `main` through | Tag |
| --- | --- | --- | --- | --- |
| `level-2` | Incident intake, causal reasoning, investigation loop, approval gate, demo platform, labelled evaluation | 9 | Pull requests 1 and 3 | `archive/level-2` |
| `level-2-hardening` | Traces as call trees, evidence checks, accounts and audit log, one-command demo | 12 | Pull request 3 | `archive/level-2-hardening` |
| `phase-1-detection-triage` | Mithal P Shetty's corrections to detection and triage, with 358 lines of tests | 1 | Pull request 4 | `archive/phase-1-detection-triage` |
| `phase-2-episode-attribution` | None yet. It pointed at the merge of pull request 4 | 0 | Pull request 4 | `archive/phase-2-episode-attribution` |
| `docs/readme-refresh` | README, banner and animated tour | 2 | Pull request 5 | `archive/docs/readme-refresh` |
| `docs/submission-complete` | Packages and traces for every incident, design document | 2 | Pull request 6 | `archive/docs/submission-complete` |
| `feat/hosted-demo` | Online demo and its CI check | 1 | Pull request 7 | `archive/feat/hosted-demo` |
| `docs/live-demo-link` | Links to the online demo | 1 | Pull request 8 | `archive/docs/live-demo-link` |

`archive/main` marks `main` just before the change.

## How preservation was checked

- **Commits:** each branch tip is an ancestor of `main`, so no commit is missing.
- **Files:** every path in every branch tip still exists in `main`.
- **Code:** every function, class and type in every branch still exists in `main`. One was renamed: `_open` in `approval/store.py` became `open`.
- **Merges:** one merge had a conflict, in the README's limitations list (`c491c47`). Both sides were kept, apart from a full stop.
- **Files removed earlier:** four hand-written files had been deleted before these branches ended. They are restored in [`backend/docs-level-1/archive`](../backend/docs-level-1/archive). A fifth, `frontend/tsconfig.tsbuildinfo`, is produced by the build and stays in the history only.

## Open an earlier version

```
git fetch --tags
git switch --detach archive/level-2
```

To bring a branch back: `git branch level-2 archive/level-2`.
