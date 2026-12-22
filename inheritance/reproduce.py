"""Replay each frozen study in a separate interpreter. No background services."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = Path(__file__).with_name("expected.json")
MODULES = (
    "demo",
    "relay.study",
    "relay.paths",
    "relay.audit",
    "relay.quotes",
    "transfer",
    "retention.study",
    "search.study",
)


def collect(name, seed):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "inheritance." + name],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        check=True,
        env={**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONIOENCODING": "utf-8"},
    )
    report = json.loads(result.stdout)
    if not isinstance(report, dict) or not report:
        raise ValueError("empty or malformed report")
    canonical = json.dumps(
        report,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed", type=int, default=0, help="interpreter hash seed, not a sample seed"
    )
    parser.add_argument("--print-digests", action="store_true")
    args = parser.parse_args()
    expected = (
        {} if args.print_digests else json.loads(EXPECTED.read_text(encoding="utf-8"))
    )
    actual = {}
    for name in MODULES:
        actual[name] = collect(name, args.seed)
        if not args.print_digests:
            print(
                "ok" if expected.get(name) == actual[name] else "changed",
                name,
                flush=True,
            )
    if args.print_digests:
        print(json.dumps(actual, indent=2))
    elif actual != expected:
        raise SystemExit(
            "Different results. Check the experiment before changing the reference."
        )


if __name__ == "__main__":
    main()
