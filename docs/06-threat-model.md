# Threat model (STRIDE, initial)

**Assets:** GitHub tokens, evidence (reveals weaknesses), user accounts, audit history,
signing and encryption keys.

**Trust boundaries:** browser/API, API/database, worker/GitHub, host/outside storage.

**Attackers:** anonymous internet user, member of another organisation, low-role member,
someone controlling a monitored repository's content, someone with database access.

| # | Threat | Mitigation | Test |
|---|---|---|---|
| T1 | Credential stuffing | Argon2id, rate limit, generic errors | Lockout and enumeration tests |
| T2 | Session theft / CSRF | HttpOnly cookie, CSRF token, expiry, revocation | Missing-token requests rejected |
| T3 | IDOR across organisations | Membership check, scoped queries, RLS, composite FKs | Two-tenant test on every route |
| T4 | Privilege escalation by a member | Server-side role checks, deny by default | Role matrix test |
| T5 | SQL injection | Parameterised queries only | Static analysis, fuzzed filters |
| T6 | Token theft from database | AES-GCM, key outside DB, never returned by API | Response and log scanning |
| T7 | Secrets captured in evidence or logs | Allow-list normalisation, redaction | Planted-canary test |
| T8 | XSS via repository names, alert text, workflow files | React escaping, no raw HTML, CSP | Hostile-string fixtures |
| T9 | Injection into reports | Auto-escaping templates, no remote resources | Hostile-string fixtures |
| T10 | SSRF | Fixed GitHub API base URL; redirects and pagination links checked against it | Off-host link rejected |
| T11 | Malicious YAML / huge responses | Safe loader, size, alias and time limits | Bomb fixtures |
| T12 | History tampering | Restricted DB role, chain, checkpoints | Tamper tests |
| T13 | False PASS from errors or partial collection | Explicit response classification, fail closed to NOT_TESTED | 403/404/429/timeout tests |
| T14 | Dependency or CI compromise | Lockfiles, pinned Actions, `pip-audit`, `npm audit`, secret scanning | CI gate |
| T15 | Prompt injection via evidence (later AI) | AI is read-only, has no tools, never sets status | Injection fixtures |
| T16 | Denial of service | Request size limits, pagination, job limits | Limit tests |

**Residual risks:** all organisations share one unauthenticated GitHub rate limit, so one
can use it up for the others; registration and member invitation reveal whether an email has an
account (no email verification yet); a compromised host exposes keys and data; no MFA in the MVP; in-process
rate limiting protects a single instance only; a database backup needs its own protection.
Do not expose the MVP to the internet before the Phase 11 review.

## Self-review, 2026-12-28 (not an independent audit)
Tested: T1, T2, T3, T4, T6, T7, T8, T9 (text is escaped), T10, T11, T12, T13, T14, T16 (limits
are per process). Open: T5 has static analysis but no fuzzing; T15 does not apply until an AI
feature exists. The residual risks above still hold, so do not expose this to the internet.
