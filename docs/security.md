# Security Notes and Threat Model

## Assets

User accounts, annotation datasets (synthetic in the demo), review decisions, audit log.

## Threats and mitigations

| Threat | Mitigation | Test |
|---|---|---|
| Unauthorised actions | JWT with 30-minute expiry (exp and sub required); role checks on every write route | test_api.py: invalid, expired and forged tokens; per-role permission tests |
| Password guessing | argon2 hashing; equal-time response for unknown users; login rate limit of 5 per minute per client | test_api.py: same response for unknown user; login rate limit |
| Malicious upload: path traversal, huge file, binary, odd format | Client filename is never used as a path; files stored as `<sha256>.<ext>` under `DATA_DIR`, read-only and never overwritten; extension allowlist (415); 20 MB streaming cap (413); NUL-byte binaries rejected before storage (415); frame and object caps | test_api.py: oversize, unsupported, path traversal; test_security.py: binary upload |
| Unsafe deserialization | Only `json.loads` and the `csv` module; no pickle or YAML; non-finite numbers rejected | test_importers.py |
| Information leak | Storage paths, password hashes and stack traces never returned; generic 500 with a request ID; secrets only from env | test_security.py: generic 500; no hashes, paths or secrets in responses |
| Tampering with history | `reviews` and `audit_events` are append-only; the API has no DELETE or PUT routes, and PATCH exists only on findings | test_security.py: append-only route check; test_api.py: audit trail |
| Expensive operations (DoS) | Rate limits: QA runs and imports 10 per minute, AI suggestions 10 per minute; caps on frames and objects per import | test_api.py, test_ai.py |
| XSS stealing the token | React escaping; strict CSP on API responses; `nosniff`, `X-Frame-Options: DENY`, `no-referrer`; token in sessionStorage with a 30-minute expiry | test_security.py: security headers |
| CSV formula injection in exports | Cells starting with `= + - @` are prefixed with `'` | test_api.py: formula injection |
| Cross-origin abuse | CORS allowlist from `CORS_ORIGINS`; a wildcard is refused in production | test_security.py: CORS, production guard |
| Weak production config | The app refuses to start with `APP_ENV=production` and a default or short (< 32 character) `JWT_SECRET` | test_security.py |
| Prompt injection via annotation text (AI assist) | Annotation fields passed only as truncated JSON data; model has no tools; output schema-validated; evidence must exist in the context; reviewer must confirm | test_ai.py |
| Secrets in logs | JSON request logs record method, path, status, latency and request ID only; no headers, bodies or prompt content | test_security.py: request log test |
| Committed secrets | `.env` git-ignored; `.env.example` holds placeholders only; gitleaks in CI | CI (Phase 7) |

## Data policy

Only synthetic data is used. No proprietary AV data, employer data or client material is included.

## Known limitations

- The rate limiter is in-memory, so it only works for a single instance. Behind a reverse proxy, uvicorn must run with `--proxy-headers` so limits apply per client, not per proxy.
- Refresh tokens are not implemented.
- Self-service signup is not implemented; an admin creates users.

## Client address for rate limits

Rate limits (sign-in) are counted per client address. A client can send any
`X-Forwarded-For` header, and Render's proxy appends to that header instead of replacing it, so
the left-most entries are chosen by the client. The address is therefore taken from the right:
with `TRUSTED_PROXY_HOPS=n`, it is the n-th entry from the right, the one written by the
outermost proxy we trust (`app/core/client_ip.py`). With `0`, the default, the header is ignored and the TCP
peer is used. A header that is too short or holds something that is not an IP address puts the
request in one shared bucket, so forged values never earn a fresh limit. Tests:
`tests/test_guest_and_client_ip.py` (forged, multiple, malformed and IPv6 values; repeated failed sign-ins).

Deployment dependency: **the hop count on Render is not verified.** Render does not document
how many entries its edge (Cloudflare, then Render's load balancer) appends to
`X-Forwarded-For`. One unofficial test observed two appended entries after the client, which
would mean `3`. `render.yaml` sets `2` as the fail-safe lower bound until a header check on the
deployed service settles it. If the true count is higher, clients behind the same Cloudflare
edge share one bucket, but forged headers still cannot reset the limit. A value higher than the
true count would let forged headers through again, so never raise it without the check. The
check: deploy a header echo, read the real `X-Forwarded-For`, set the count, then send failed
sign-ins with a different forged `X-Forwarded-For` each time and confirm they are still refused
with 429, and that two different networks are limited separately.

## Read-only guest demo

`GUEST_DEMO_ENABLED=true` replaces the sign-in form with a demo picker ("Guest (read-only)", then "Enter the demo"; other roles are listed but locked, and `?password=1` still shows the password form). It signs the
visitor in, without a password, as the existing `viewer@demo.local` account. The server refuses it unless
that account is active with the viewer role, and the token carries a `guest` claim. For a guest token the
auth dependency refuses every method other than GET, HEAD and OPTIONS with 403,
before any route runs, so the limit does not depend on hidden buttons. Turning guest mode off,
or pointing `GUEST_DEMO_EMAIL` at another account, invalidates guest tokens at once. Guest
sign-ins are limited to 20 per minute per client. Admin-only reads stay closed through the
role. Off by default; the sample data it shows is synthetic.
