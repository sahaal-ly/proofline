# Product requirements and MVP scope

Status: **proposed, awaiting approval**. Nothing described here is implemented yet.

## 1. Problem
Teams prove security controls with screenshots and spreadsheets that go stale and cannot be
re-checked. PROOFLINE collects technical evidence from source systems, evaluates it with
deterministic rules, and keeps a verifiable history.

**Core promise:** every status on screen traces to a rule version and to stored evidence.

## 2. Users and jobs
| User | Job |
|---|---|
| Developer / team lead | See which repositories miss a control and how to fix it |
| Security consultant | Produce an evidence-backed assessment for a client |
| Auditor / reviewer (read-only) | Verify a result, its evidence and its integrity |

## 3. Functional requirements (MVP)
- FR1 Register, log in, create an organisation; roles `owner`, `analyst`, `viewer`.
- FR2 Connect GitHub with a read-only credential; choose repositories.
- FR3 Collect evidence on demand and on a schedule, with source, time and collector version.
- FR4 Evaluate ten controls into PASS, FAIL, NEEDS_REVIEW, NOT_TESTED, STALE_EVIDENCE.
- FR5 Show why: inputs used, rule version, evidence links, remediation.
- FR6 Detect changes between collections; open and resolve findings.
- FR7 Verify evidence hashes and the audit chain; export a signed checkpoint.
- FR8 Export an HTML assessment report that prints to PDF.

## 4. Non-functional requirements
- Runs with `docker compose up` on an 8 GB Apple Silicon Mac.
- Tenant isolation enforced in the application **and** in PostgreSQL.
- No secret in the repository, the browser or the logs.
- Same evidence + same rule version + same evaluation time = same result.

## 5. Scope
| In MVP (v0.1) | After MVP | Not planned |
|---|---|---|
| GitHub collector | GitHub App authentication | "ISO certified" claims |
| 10 GitHub controls | Docker configuration collector | Manual compliance scores |
| Drift and findings | AWS read-only collector | Agents on user machines |
| Integrity and checkpoints | Native PDF generation | Auto-remediation (needs write access) |
| HTML report | AI analyst | Billing, SSO, custom rule builder |
| Core screens | Manual evidence upload | Microservices, Kubernetes |

**Change during Phase 4:** a token-free collector for public repositories was built ahead of
Phase 7, so the evidence screens show real data rather than fixtures.

## 6. Requirements I am challenging
1. **Docker, AWS, AI and PDF in the first release.** Each is a project of its own. One
   integration that is correct and tested is more convincing than three shallow ones.
2. **"Continuous".** The MVP polls on a schedule. A setting changed and reverted between two
   collections is invisible. Say "scheduled", not "real time".
3. **Compliance percentage.** A single score hides what was never tested. Show counts per
   status; any pass rate keeps NOT_TESTED and STALE in the denominator.
4. **ISO 27001.** A repository setting is partial evidence for an Annex A control, never
   proof that the control is met. The UI says "supports" rather than "satisfies".
5. **Tamper-proofing.** We can offer tamper *detection* within stated limits (see doc 05).
6. **File uploads.** No MVP feature needs them, so there is no upload endpoint to attack.
   The "secure file uploads" requirement applies when manual evidence arrives.
7. **Frontend in Phase 9.** Building all UI at the end hides API design mistakes. Add a thin
   screen with each backend slice; Phase 9 becomes design polish.
