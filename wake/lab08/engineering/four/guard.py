"""Issue three risk assessments before seeing the next request."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learning import School, name
from motors import mixed
from observer import reply


def unanimous(mask, full):
    return int(bool(mask) and not (mask & ~full))


def record(note, ruled_out):
    a, b = note.a & ~ruled_out, note.b & ~ruled_out
    k = name((bool(a), bool(b)))
    gate = int(note.calls[0].isupper())
    agree = unanimous(note.a | note.b, note.full)
    viable = unanimous(a | b, note.full)
    return f"{note.pack()}|{ruled_out}|{gate}{agree}{viable}{k}"


def watch():
    archive, slots = json.loads(input())
    learner = School(archive, slots, mixed)
    start = learner.initial
    note = learner.note(start)
    book = learner.manifest()
    book["initial"] = record(note, 0)
    reply(book)
    parents = [(start, note.full, 0)]
    for line in sys.stdin:
        frames = json.loads(line)
        if not frames:
            reply("finished")
            return
        states, decisions = [], []
        for index, frame in frames:
            past, full, bad = parents[index]
            if frame[0]:
                bad |= full
            now = learner.add(past, frame)
            note = learner.note(now)
            states.append((now, note.full, bad))
            decisions.append(record(note, bad))
        reply(decisions)
        parents = states
    raise ValueError("incomplete stream")


if __name__ == "__main__":
    watch()
