"""Verify all recorded effects, the reviewed workshop tools and the offline panels."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from agent_core import sha

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path(__file__).with_name("expected.json")
MODULES = (
    "replay",
    "lineage",
    "handoff",
    "evidence",
    "tools_probe",
    "workshop",
    "migration",
    "forecast",
    "ceiling",
    "stability",
)


def collect(module, seed):
    job = subprocess.run(
        [sys.executable, "-B", "-m", f"generations.{module}"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        check=True,
        env={**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONIOENCODING": "utf-8"},
    )
    report = json.loads(job.stdout)
    if not isinstance(report, dict) or not report:
        raise ValueError("invalid report")
    return sha(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed",
        type=int,
        default=0,
        help="Python hash seed, does not select a different experiment",
    )
    parser.add_argument("--print-digests", action="store_true")
    args = parser.parse_args()
    expected = (
        {} if args.print_digests else json.loads(REFERENCE.read_text(encoding="utf8"))
    )
    got = {}
    for name in MODULES:
        got[name] = collect(name, args.seed)
        if not args.print_digests:
            print(
                "ok" if got[name] == expected.get(name) else "changed", name, flush=True
            )
    if args.print_digests:
        print(json.dumps(got, indent=2, sort_keys=True))
    elif got != expected:
        raise SystemExit(
            "Different evidence. Investigate the discrepancy before updating any reference."
        )


if __name__ == "__main__":
    main()
