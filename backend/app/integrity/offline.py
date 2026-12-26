"""Check an exported chain against an exported checkpoint, without the server or database.

    python -m app.integrity.offline chain.json checkpoint.json --public-key HEX

Keep your own copy of the public key: the one inside the checkpoint file is not trusted.
This checks the chain only. Checking evidence records needs the database.
"""

import argparse
import json
import sys
from pathlib import Path

from app.integrity import chain, signing
from app.integrity.schemas import CheckpointData


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a PROOFLINE chain export")
    parser.add_argument("chain", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--public-key", required=True)
    args = parser.parse_args(argv)

    export = json.loads(args.chain.read_text())
    checkpoint = CheckpointData.model_validate_json(args.checkpoint.read_text())
    links = [chain.Link(**entry) for entry in export["entries"]]
    problems = chain.check(links, export["org_id"])
    problems += signing.check(checkpoint, links, export["org_id"], args.public_key)

    for problem in problems:
        print(f"FAIL entry {problem.seq}: {problem.detail}")
    if problems:
        return 1
    print(f"OK: {len(links)} entries are consistent; signed up to entry {checkpoint.seq}")
    if len(links) > checkpoint.seq:
        print(f"Entries after {checkpoint.seq} are not covered by this checkpoint")
    return 0


if __name__ == "__main__":
    sys.exit(main())
