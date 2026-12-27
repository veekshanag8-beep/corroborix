# Evaluation results

Run `python -m evaluation.run` from the repository root to repeat these numbers. All incidents are synthetic, and the same people and AI assistant wrote both the engine and the incidents. Real incidents will be harder.

## Headline: the held-out set

These 20 scenarios were written after the diagnosis rules were frozen, and scored once. Each has three random variants (names, times, values), so 60 cases are really 20 different problems.

| Measure | Result |
| --- | --- |
| Verdict correct (incident, false alarm, too little evidence) | 60/60 |
| False alarms or empty cases called incidents | 0/12 |
| Failure domain correct | 42/42 |
| Root cause named, where one can be named | 27/39 (9 of 13 problems) |
| Named causes that were right | 27/27 |
| Abstained when no cause can be named | 21/21 |
| Causal chain correct, when a cause was named | 27/27 |
| Citations that resolve to a record | 183/183 |

It named no wrong cause. It missed four causes it could have named, and said so each time:

- a service account that was switched off
- a partner's outage reported only by the caller's own log
- a pool filled by a traffic surge
- a data volume that was shrunk

These misses were **not** used to improve the engine. The first score is in `held_out_first_run.json`. After it, three parts changed for reasons found on the live platform: which sources are read to measure reach, how back-to-back incidents are told apart, and which readings count towards demand. The held-out result stayed the same.

## All four sets

| Set | Scenarios | Status | Causes named | Named causes that were right | Verdicts |
| --- | --- | --- | --- | --- | --- |
| Held out | 20 | Unseen, scored once | 27/39 | 27/27 | 60/60 |
| Second look, first run | 20 | Unseen at that time | 22/36 | 22/28 | 60/60 |
| Second look, now | 20 | Used to fix the engine | 39/39 | 39/39 | 60/60 |
| First look, first run | 16 | Unseen at that time | 15/36 | 15/18 | 42/48 |
| First look, now | 16 | Used to fix the engine | 36/36 | 36/36 | 48/48 |
| Development | 26 | Used to build the engine | 48/48 | 48/48 | 78/78 |

Only the "unseen" rows estimate performance on new incidents. The others show that nothing broke.

One second-look label was corrected after its first run: the error said "API version v1 was retired", and the label had claimed that no cause could be named. The first-run row counts it as scored then.

## Live platform

Nine different faults were caused on the running demo platform, one after another, in two rounds. The first round, on the earlier code, got 8 of 9 right. It was confused by the fault before. After that was fixed, replaying every recorded capture gave the right change each time. The second round, in reverse order on the fixed code, got 9 of 9. Cases opened 7 to 20 seconds after the change.

## Does counting origins matter?

`without_independence` in `results.json` repeats every case while treating each record as its own witness. Grades rise in 6 of 246 cases: 3 of 78 in development and 3 of 60 in the held-out set. The effect is small, because the grade also needs a passing causal test. It shows up where one source repeats itself.

## Confidence

Grades follow fixed rules and are not probabilities. On the held-out set, all 6 HIGH and all 21 MEDIUM claims were right. That is too few cases to call the grades calibrated.
