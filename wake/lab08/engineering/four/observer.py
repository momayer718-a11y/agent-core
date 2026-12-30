"""Synchronous pipe reader. Retain one immutable state per distinct prefix."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learning import School, ticks


def reply(value):
    print(json.dumps(value, separators=(",", ":")), flush=True)


def serve(family):
    archive, slots = json.loads(input())
    law = School(archive, slots, family)
    reply(law.manifest())
    parents = [law.initial]
    for line in sys.stdin:
        batch = json.loads(line)
        if not batch:
            reply("finished")
            return
        next_states = [law.add(parents[key], frame) for key, frame in batch]
        reply([law.note(state).pack() for state in next_states])
        parents = next_states
    raise ValueError("incomplete run")


if __name__ == "__main__":
    serve(ticks)
