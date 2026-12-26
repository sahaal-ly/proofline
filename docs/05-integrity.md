# Evidence integrity design

## Per evidence record
1. Redact the source response.
2. `raw_sha256` = SHA-256 of the stored redacted bytes.
3. Normalise to a versioned schema; serialise as canonical JSON (RFC 8785);
   `normalised_sha256` = SHA-256 of those bytes.
4. `record_sha256` = SHA-256 of canonical JSON of {org_id, id, run_id, asset_id,
   evidence_type, source_uri, collected_at (UTC, microseconds), collector_version,
   schema_version, http_status, outcome, raw_sha256, normalised_sha256}.

All of this page is built except finding events, which do not exist yet. Control results are
hashed, chained as `evaluation.recorded` and checked during verification.

Redaction removes fields by name and drops parts no control needs. It cannot clean secrets
written into free text that is kept, such as a ruleset parameter. The hash covers the
**redacted** response, so it cannot be compared with GitHub's original.

## Audit chain (one per organisation)
`entry_hash = SHA-256(canonical{org, seq, prev_hash, event_type, actor, payload_sha256, occurred_at})`

Chained today: evidence (`record_sha256`), organisation creation, member changes and
repository changes. Sign-in events are not. Appends lock `audit_chain_heads` so two writers
cannot fork the chain.

Evidence collected before the chain existed is added by the migration as `evidence.adopted`.
The chain vouches for those records from the upgrade, not from their collection time.

## Checkpoints
An Ed25519 signature over {org, seq, head_hash, time}. The private key lives outside the
database. You export the checkpoint somewhere the server cannot rewrite (for example a GitHub
release asset or another machine). Verification can run offline with a small standalone script
and the public key.

A checkpoint is only signed after verification passes. The key is `PROOFLINE_SIGNING_KEY`;
in the local stack it sits in `.env` on the same machine, so whoever controls that machine
has both the database and the key.

## Verification
Recompute record hashes, walk the chain, confirm the sequence has no gaps, compare with the
head, stored checkpoints and one supplied checkpoint. Every mismatch is counted; the first 50
are listed. It reads one database snapshot.

Offline, from `backend/`, with the public key you noted earlier (this checks the chain and
checkpoint, not the evidence records):

```bash
uv run python -m app.integrity.offline chain.json checkpoint.json --public-key <hex>
```

Changing the signing key makes earlier checkpoints fail verification. There is no key
rotation yet.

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
