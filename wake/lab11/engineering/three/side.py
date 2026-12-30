"""Replay the second book of decisions with a naturally carried name."""

import json
from score import run


if __name__ == "__main__":
    print(json.dumps(run(True), separators=(",", ":"), sort_keys=True))
