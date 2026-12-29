# Demo guide

## One command

```
python start.py --demo
```

On Windows, `python` may open the Microsoft Store instead. Then use `backend\.venv\Scripts\python start.py --demo`.
The first run installs what is missing and needs the internet. Later runs do not. No API key is needed.
Close anything that uses ports 8000 or 8200 to 8206.

| Time | What happens |
| --- | --- |
| 0:00 | Six services start. Corroborix learns what normal looks like |
| 0:40 | Two settings are changed. One is harmless and there to mislead. The other makes database lookups slowly worse |
| 1:00 | Corroborix opens a case, about 20 seconds after the change. **No run has failed yet** |
| then | It prints the six stages, every read with what it changed, the evidence, the rejected explanation and the advice, and stops at the approval gate |

The rates database is simulated: its delay grows with a counter. The services, requests, traces and detection are real.
Add `--exit` to stop everything after printing.

## Talk track, about 5 minutes

1. **The problem (30 s).** Fifteen log lines from one process are one witness. The latest change is often not the cause.
2. **Start (30 s).** Run the command. While it learns, show the six green services on http://localhost:8000.
3. **Detection (30 s).** Only charge-pricing turns orange. No run has failed.
4. **Investigation (60 s).** Open the case. "Where the time goes" shows that charge-pricing is waiting and rates-db is slow.
   Then "Investigation": the metrics say it is slow, so the traces are asked for, they name rates-db, so its changes are asked for. Each line shows the GET request that was sent.
5. **Diagnosis (60 s).** "Explanations compared": the misleading change is rejected with a reason, and more incoming work stays open because nobody measured it.
6. **Recommendation (45 s).** Current and proposed value, risk, pass and fail limits, rollback and what a rollback cannot repair.
7. **Approval (45 s).** Try to decide without signing in: there is only a sign-in form. Sign in with the account printed in the terminal. Send it back with a question that names a service, such as "Do the metrics of revenue-warehouse show it too?". Revision 2 keeps the evidence, asks that service first and answers. Then approve revision 2.
8. **The point (30 s).** Open http://localhost:8200. The setting has not changed. A person has to do it.

## If a judge wants to break it

On http://localhost:8200 any setting can be set to any valid value.

| Fault | Expected |
| --- | --- |
| Cut the connection pool | Cause identified, with the demand calculated |
| Raise parallel requests | Rate limit identified |
| Partner renames a column | Followed upstream to the partner feed |
| Slow it down, nothing fails | Detected. The change is only *suspected*, because nothing proves how |
| Harmless change | No case |

## If something goes wrong

| Problem | Do this |
| --- | --- |
| A port is in use | Close the other program, or stop an earlier `start.py` |
| No case after 40 seconds | Press **Investigate now** |
| No live platform at all | `corroborix investigate examples/incidents/two-hop-column-dropped.zip` |
| Lost the password | `corroborix account add <name> --role approver` |

Each demo keeps its cases in its own folder, `.run/demo-<time>`. Rehearse once on the computer you will present with.

## Sample outputs

- [Approval packages](../submission/approval_packages), as JSON and readable text
- [Reasoning traces](../submission/reasoning_traces)
- [Level 1 output](../submission/level_1)
