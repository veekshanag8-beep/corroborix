# Security

## Main rule

**Corroborix cannot change an investigated system.** Its HTTP client has only a GET method and a fixed list of addresses. An approval
is a row in a database, and nothing reads that row to act on it.

Checked by `test_corroborix_only_ever_sends_get` (records every request that reaches the services) and
`test_attempted_remediation_execution`.

## Who can approve

- Only a signed-in account with the `approver` role. `viewer` accounts are refused.
- The name and role come from the server's records. A name or role in the request is refused.
- Passwords are hashed with scrypt. Sessions last 8 hours, are stored as hashes, and use an `HttpOnly`, `SameSite=Strict` cookie.
- Five wrong passwords block that account for five minutes.
- A decision needs the package's exact SHA-256. A changed, replaced or already decided package is refused.
- Decisions and refused attempts are written to an append-only log chained by hash.

The first start creates one approver and prints its password once, in the terminal. Add people with:

```
corroborix account add maya --name "Maya Rao" --role approver
```

The password is asked for, or read from `CORROBORIX_PASSWORD`. It is never an argument, since those show in the process list.

## Untrusted evidence

| Threat | Handling |
| --- | --- |
| Secrets and personal data in logs | Masked at intake, before storage or display |
| Instructions hidden in a log or ticket | Flagged, shown, and never used as support |
| ZIP path tricks, links, encryption, decompression bombs | Refused |
| Oversized files or answers | 20 MB a file, 200 MB in all, 5 MB an answer, 50,000 records |
| Unreadable JSON, very deep nesting | Refused with a reason |
| Requests from other websites | Need a custom header and the same origin |

## What it does not protect against

- **Someone who can write to the database file.** Hash chains show edits, but this person could rebuild the whole chain.
- **Someone who can reach the port** can block an account for five minutes by typing wrong passwords.
- **Reading and uploading need no sign-in** unless `CORROBORIX_REVIEW_TOKEN` is set, which guards uploads and decisions. Reading is always open. Keep the port private.
- **No HTTPS of its own.** Put it behind a proxy with TLS on a network.
- **Masking uses patterns** and can miss unusual formats.
- **Evidence that lies.** Origins are recorded, not verified.
- No outside security review has been done.
