"""Append-only in-memory decision journal for the experiment, one batch per reader."""

import json
import sys
from zlib import crc32


def stamp(entries):
    return f"{crc32('/'.join(entries).encode('ascii')):08x}"


class Book:
    def __init__(self, rule, build):
        self.answers = rule["answers"]
        if (len(rule["channels"]) != 7 or len(self.answers) != 3
                or any(len(k) != 1 or len(v) != 1 for k, v in self.answers.items())):
            raise ValueError("unexpected coding width")
        self.bits = {q: 1 << i for i, q in enumerate(sorted(self.answers))}
        self.sense = build(rule)
        self.events = []
        self.seals = []
        self.phase = "start"

    def append(self, records, next_phase):
        self.events.append(tuple(records))
        self.seals.append(stamp(records))
        self.phase = next_phase
        return self.seals[-1]

    def put(self, phase, records):
        if (phase != self.phase or type(records) is not list or not records
                or any(type(s) is not str for s in records)):
            raise ValueError("operation out of order")
        if self.events and len(records) != len(self.events[0]):
            raise ValueError("batch changed")
        if phase == "start":
            saved = [s + "".join(map(str, self.sense(s))) + "0" for s in records]
            return self.append(saved, "ask")
        saved = []
        for line, prior in zip(records, self.events[-1], strict=True):
            if phase == "ask":
                if len(line) != 8:
                    raise ValueError("invalid opening")
                query, opening = line[0], line[1:]
                if query not in self.bits:
                    raise ValueError("unseen query")
                flags = self.sense(opening)
                live = "".join(str(f | int(p)) for f, p in zip(flags, prior[-len(flags)-1:-1], strict=True))
                # A decision is fixed before the work's result is available.
                saved.append(line + self.answers[query] + live + prior[-1])
            elif phase == "see":
                if len(line) != 8 or line[0] not in "0123456789":
                    raise ValueError("missing result")
                result, close = line[0], line[1:]
                sticky = int(prior[-1])
                if result != prior[8]:
                    sticky |= self.bits[prior[0]]
                saved.append(line + "".join(map(str, self.sense(close))) + str(sticky))
            else:
                raise ValueError("unknown operation")
        return self.append(saved, "see" if phase == "ask" else "ask")

    def finish(self):
        if self.phase != "ask" or len(self.events) < 3:
            raise ValueError("incomplete journal")
        if list(map(stamp, self.events)) != self.seals:
            raise ArithmeticError("previously issued decision changed")
        self.phase = "closed"
        return self.events


def serve(build):
    rule = json.loads(sys.stdin.readline())
    book = Book(rule, build)
    for text in sys.stdin:
        name, entries = json.loads(text)
        if name == "finish":
            print(json.dumps(book.finish(), separators=(",", ":")), flush=True)
            return
        print(book.put(name, entries), flush=True)
    raise ValueError("unexpected end")
