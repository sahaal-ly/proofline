# Evidence integrity design

## Per evidence record
1. Redact the source response.
2. `raw_sha256` = SHA-256 of the stored redacted bytes.
3. Normalise to a versioned schema; serialise as canonical JSON (RFC 8785);
   `normalised_sha256` = SHA-256 of those bytes.
4. `record_sha256` = SHA-256 of canonical JSON of {org_id, id, run_id, asset_id,
   evidence_type, source_uri, collected_at (UTC, microseconds), collector_version,
   schema_version, http_status, outcome, raw_sha256, normalised_sha256}.

Steps 1-4 are built. Verification, the audit chain and checkpoints are not.

Redaction removes fields by name and drops parts no control needs. It cannot clean secrets
written into free text that is kept, such as a ruleset parameter. The hash covers the
**redacted** response, so it cannot be compared with GitHub's original.

## Audit chain (one per organisation)
`entry_hash = SHA-256(canonical{org, seq, prev_hash, event_type, actor, payload_sha256, occurred_at})`

Evidence creation events carry `record_sha256`; evaluations, finding changes and security
events are chained too. Appends lock `audit_chain_heads` so two writers cannot fork the chain.

## Checkpoints
An Ed25519 signature over {org, seq, head_hash, time}. The private key lives outside the
database. You export the checkpoint somewhere the server cannot rewrite (for example a GitHub
release asset or another machine). Verification can run offline with a small standalone script
and the public key.

## Verification
Recompute record hashes, walk the chain, confirm sequence has no gaps, compare with the head
and with every supplied checkpoint. Report the first mismatch.

## What this does and does not prove
| Threat | Detected? |
|---|---|
| Evidence row edited, chain untouched | Yes |
| Chain entry edited, removed or reordered in the middle | Yes |
| Whole chain rewritten by a database administrator | Only against an exported checkpoint |
| Latest entries truncated | Only if an exported checkpoint covers them |
| Attacker controls the application and signing key | No, for anything signed afterwards |
| Collector compromised, records false data | No: a hash proves consistency, not truth |
| Time of collection | Server clock only; no trusted timestamping in the MVP |

Never describe this as "immutable" or "tamper-proof".
