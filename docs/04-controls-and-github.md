# Initial controls and GitHub permissions

ISO/IEC 27001:2022 Annex A references are **indicative mappings** chosen by this project.
They are not an audit opinion or certification.

## Ten controls (per repository, default branch)
| ID | Check | Annex A | Severity |
|---|---|---|---|
| PL-GH-01 | Changes require a pull request | 8.32, 8.4 | High |
| PL-GH-02 | At least one approval required; stale approvals dismissed | 8.32, 5.3 | High |
| PL-GH-03 | At least one required status check before merge | 8.29 | Medium |
| PL-GH-04 | Force push and branch deletion blocked | 8.4 | High |
| PL-GH-05 | Secret scanning and push protection enabled | 8.12, 5.17 | High |
| PL-GH-06 | No open secret scanning alerts | 5.17 | Critical |
| PL-GH-07 | Dependabot alerts enabled; no critical/high open past the age limit (default 7/30 days) | 8.8 | High |
| PL-GH-08 | Code scanning configured with an analysis in the last 30 days | 8.28 | Medium |
| PL-GH-09 | Workflow token defaults to read-only and cannot approve pull requests | 8.2, 8.9 | High |
| PL-GH-10 | Third-party Actions pinned to a full commit SHA | 5.21, 8.9 | Medium |

PL-GH-01 to 04 must merge **classic branch protection and rulesets**; checking only one gives
false results. Bypass actors make a result NEEDS_REVIEW.

## Evaluation semantics
1. No usable evidence (never collected, or permission denied) -> `NOT_TESTED`.
2. Evidence older than the limit (default 24 h) -> `STALE_EVIDENCE`, previous result kept
   in `last_determinate_status`.
3. Ambiguous or bypassable configuration -> `NEEDS_REVIEW`.
4. Otherwise `PASS` or `FAIL`.

Across repositories: FAIL > NEEDS_REVIEW > STALE_EVIDENCE > NOT_TESTED > PASS. No assets means
NOT_TESTED.

**An API error is not a configuration.** GitHub can answer 403 or 404 for a missing
permission, a disabled feature or a plan limit. Each collector classifies the response
explicitly; anything unrecognised becomes NOT_TESTED, never PASS or FAIL.

## Built: public collector (`github-public/2`)
No token. For a public repository it reads the repository, its default branch, the ruleset
rules of that branch, and up to 10 workflow files. The latest commit is dropped from the
branch response. Workflow files are not stored: only each file's path, blob SHA and `uses:`
values are kept.

## Built: rules
Results are worked out after each collection, from that run's evidence only. A record that
is missing, failed to collect or fails its hash check gives NOT_TESTED.

| Control | Possible results without a token |
|---|---|
| PL-GH-01 to 04 | FAIL: branch unprotected and no ruleset provides it. NEEDS_REVIEW: a ruleset provides it, but bypass actors are invisible. NOT_TESTED: the branch is protected and only classic protection could provide it. **PASS is not possible yet.** |
| PL-GH-05 to 09 | NOT_TESTED (no collector) |
| PL-GH-10 | PASS, FAIL or NOT_TESTED |

PL-GH-10 treats owners other than `actions/` and `github/` as third party. It covers job and
step `uses:` values, not images or downloads started from `run:` steps.

Staleness (24 hours) is applied when results are read. Per-organisation settings for age and
limits are not built.

## GitHub permissions (read-only, selected repositories)
Fine-grained personal access token with expiry. **These are expected values, not yet verified.**
Phase 7 confirms each against a real test repository using GitHub's
`X-Accepted-GitHub-Permissions` response header.

| Repository permission (read) | Used for |
|---|---|
| Metadata | Repository details, rulesets |
| Administration | Classic branch protection, Actions workflow permissions, security settings |
| Contents | Workflow files (PL-GH-10) |
| Secret scanning alerts | PL-GH-06 |
| Dependabot alerts | PL-GH-07 |
| Code scanning alerts | PL-GH-08 |

Caveats:
- "Administration: read" is broad. The integrations screen must say what it can see.
- "Contents: read" exposes source code. PROOFLINE fetches only `.github/workflows/`.
- On GitHub Free, branch protection is available for public repositories, not private ones.
  Some scanning features also depend on plan.
- The token is checked at connect time; a token with write access is rejected where GitHub
  lets us detect it. Detection is not guaranteed.

## Secrets inside evidence
Secret scanning responses can contain the leaked secret. The collector requests them with
`hide_secret=true` **and** removes the field again before storage. Tests assert no secret value
reaches the database or logs.
