# API

Base address: `http://127.0.0.1:8000`. FastAPI's interactive page is at `/docs`.

Every `POST` needs the header `X-Corroborix-Request: 1`, and `X-Review-Token` if `CORROBORIX_REVIEW_TOKEN` is set.

| Method and path | Sign-in | Purpose |
| --- | --- | --- |
| `GET /review/cases` | no | List cases with verdict and state |
| `GET /review/cases/{id}` | no | Latest package, decisions, approval validity and history |
| `GET /review/cases/{id}/revisions/{n}` | no | One revision |
| `GET /review/cases/{id}/revisions/{n}/report.md` | no | Readable report |
| `POST /review/uploads?filename=x.zip` | no | Investigate a ZIP or JSON file, sent as the raw body |
| `GET /review/live` | no | State of the watched services |
| `POST /review/live/investigate` | no | Open a case now, if something is failing |
| `GET /review/session` | no | Who is signed in |
| `POST /review/session` | no | Sign in: `username`, `password` |
| `POST /review/session/end` | yes | Sign out |
| `POST /review/cases/{id}/revisions/{n}/decision` | **approver** | `decision`, `reason`, `package_sha256`, optional `withdraw` |
| `GET /review/audit` | yes | Every recorded event |

`decision` is `APPROVED`, `REJECTED` or `SENT_BACK`. **No route changes an investigated system.**

| Status | Meaning |
| --- | --- |
| 401 | Not signed in, or wrong password |
| 403 | Not an approver, or the request came from another site |
| 409 | Already decided, replaced, or the hash does not match |
| 413, 422 | File too large, or it cannot be investigated (the reason is given) |
| 429 | Too many wrong passwords |
