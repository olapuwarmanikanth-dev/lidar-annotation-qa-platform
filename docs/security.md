# Security Notes and Threat Model

## Assets

User accounts, annotation datasets (synthetic in the demo), review decisions, audit log.

## Threats and mitigations

| Threat | Mitigation | Test |
|---|---|---|
| Unauthorised actions | JWT with 30-minute expiry; role checks on every write route | test_permissions.py |
| Password guessing | argon2 hashing; login rate limit of 5 per minute per IP | test_ratelimit.py |
| Malicious upload: path traversal, huge file, odd format | Client filename is never used as a path; files stored as `<sha256>.<ext>` under `DATA_DIR`; extension and content-type allowlist; 20 MB streaming cap | test_upload_security.py |
| Unsafe deserialization | Only `json.loads` and the `csv` module; no pickle or YAML load | code review + test |
| Information leak | Storage paths and stack traces never returned; generic 500 responses; secrets only from env | API response test |
| Tampering with history | `reviews` and `audit_events` are append-only, with no update/delete routes | test_audit.py |
| Expensive operations (DoS) | QA runs rate-limited; caps on frames and objects per import | test_ratelimit.py |
| XSS stealing the token | React escaping; strict CSP header; token kept in memory/sessionStorage with short expiry | header test |
| Prompt injection via annotation text (AI assist) | Annotation fields passed as JSON data; model has no tools; output schema-validated; reviewer must confirm | test_ai_triage.py |
| Committed secrets | `.env` git-ignored; `.env.example` holds placeholders only; gitleaks in CI | CI |

## Data policy

Only synthetic data is used. No proprietary AV data, employer data or client material is included.

## Known limitations

- The rate limiter is in-memory, so it only works for a single instance.
- Refresh tokens are not implemented.
- Self-service signup is not implemented; an admin creates users.
