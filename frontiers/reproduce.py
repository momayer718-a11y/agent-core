"""Run isolated local studies and compare stdout with checked-in fingerprints."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MODULES = (
    "context_os.study",
    "context_os.absence",
    "inference.study",
    "inference.audit",
    "allocation.study",
    "compiler.study",
    "flow.study",
    "coordination.study",
    "specialization.study",
    "attribution.study",
    "composition.study",
    "refinement.study",
    "kernel.lab",
    "kernel.contracts",
    "kernel.rewind",
    "kernel.hidden",
    "kernel.batch",
)
ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path(__file__).with_name("expected.json")


def collect(module, seed):
    out = subprocess.run(
        [sys.executable, "-B", "-m", "frontiers." + module],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        env={**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONIOENCODING": "utf-8"},
    ).stdout.replace(b"\r\n", b"\n")
    if not out.strip():
        raise RuntimeError(f"{module} produced no report")
    return hashlib.sha256(out).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed", type=int, default=0, help="Interpreter hash seed only"
    )
    parser.add_argument(
        "--print-digests", action="store_true", help="Print digests without comparing"
    )
    args = parser.parse_args()
    expected = (
        {} if args.print_digests else json.loads(REFERENCE.read_text(encoding="utf-8"))
    )
    observed = {}
    for module in MODULES:
        observed[module] = collect(module, args.seed)
        if not args.print_digests:
            status = "ok" if observed[module] == expected.get(module) else "changed"
            print(status, module, flush=True)
    if args.print_digests:
        print(json.dumps(observed, indent=2))
    elif expected != observed:
        raise SystemExit(
            "Reports changed. Inspect individual studies before updating the reference."
        )


if __name__ == "__main__":
    main()
