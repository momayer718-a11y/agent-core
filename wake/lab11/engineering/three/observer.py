"""Stateless reader of a prepublished three-symbol book. No physical simulator."""

import json
from pathlib import Path
import sys

WORD = "012210"


def serve():
    books = json.loads(Path(__file__).with_name("joint.json").read_bytes())
    for line in sys.stdin:
        site, live, packets = json.loads(line)
        book = books[site][WORD]
        masks = []
        for msg, late, visible in packets:
            advice = book[(int(msg)*6 + late)*4 + visible]
            if advice < 0:
                raise ValueError("Incompatible receipt")
            masks.append(advice & live)
        print(json.dumps(masks, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    serve()
