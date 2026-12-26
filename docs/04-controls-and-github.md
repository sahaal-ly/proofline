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

| Control | Without a token | With a token |
|---|---|---|
| PL-GH-01 to 04 | FAIL, NEEDS_REVIEW or NOT_TESTED; never PASS | PASS from classic protection enforced on administrators with no bypass allowances. A ruleset passes only if its bypass list is visible and empty. |
| PL-GH-05 to 09 | NOT_TESTED | PASS, FAIL or NOT_TESTED |
| PL-GH-10 | PASS, FAIL or NOT_TESTED | Same |

GitHub returns `bypass_actors` only to users with write access to the ruleset, so a read-only
token is expected to leave ruleset-based requirements at NEEDS_REVIEW.

GitHub's documentation does not specify error messages, so no result depends on one. A refused
or not-found request is NOT_TESTED, even where it may mean "disabled" (Dependabot, code
scanning).

## Built: token collector (`github-token/1`)
Adds classic branch protection, ruleset bypass lists, security settings, open secret alert
count (`hide_secret=true`), critical and high Dependabot alerts, latest code scanning
analysis and workflow token permissions. Only the fields the rules use are stored; user names,
alert details and secrets are not. Run once with a real fine-grained token against this repository (public, classic branch
protection): every request the rules use returned data. Private repositories and rulesets with
bypass lists have only been tested against fixtures.

The token is encrypted with AES-256-GCM, bound to its organisation, never returned by the API
and sent only to `api.github.com`. Only fine-grained tokens are accepted.

## Scheduled collection
The `worker` service finds due repositories through `app_due_assets()`, a database function
that returns ids only across organisations, then collects each inside that organisation's
row-level security context. The API's database role can also call it.

PL-GH-10 treats owners other than `actions/` and `github/` as third party. It covers job and
step `uses:` values, not images or downloads started from `run:` steps.

Staleness (24 hours) is applied when results are read. Per-organisation settings for age and
limits are not built.

## GitHub permissions (read-only, selected repositories)
Fine-grained personal access token with expiry. A real collection succeeded with all of
them read-only; removing them one at a time to prove each is needed has not been done.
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
