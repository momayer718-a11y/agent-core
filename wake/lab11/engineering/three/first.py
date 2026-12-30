"""Replay predictions made without the carried receipt."""

import json
from score import run


if __name__ == "__main__":
    print(json.dumps(run(False), separators=(",", ":"), sort_keys=True))
