"""Run the independently published counting routines through the corrected entry."""

import json
from pathlib import Path
import sys

import regions


def measure(*, development=False):
    if development:
        prior = json.loads(Path(__file__).with_name("development.json").read_bytes())
        return regions.measure(prior, 5)
    prior = json.loads(Path(__file__).with_name("holdout.json").read_bytes())
    return dict(six=regions.measure(prior), nine=regions.nine())


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--development"]):
        raise SystemExit("expected no arguments or --development")
    print(json.dumps(measure(development=bool(sys.argv[1:])), indent=2, sort_keys=True))
