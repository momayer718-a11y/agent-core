"""Hold a local prediction immediately or after intervening ordinary work."""

import json
import sys

if __name__ == "__main__":
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from ledger import Book
from relations import combined


COLUMNS = ("instant", "once", "twice", "diverse", "next", "previous", "reply")


class Memory:
    """One observed run, at most one anomalous station in this experiment."""

    def __init__(self):
        self.signal = 0
        self.count = 0
        self.others = 0
        self.excused = False
        self.wrong = 0

    def close(self, signal, job=0, failed=False):
        if signal not in (0, 1, 2, 4):
            raise ValueError("outside the one-incident experiment")
        if failed:
            self.wrong |= job
        if signal != self.signal:
            self.signal = signal
            self.count = self.others = 0
            self.excused = False
        elif signal and job:
            if job == signal:
                self.excused = not failed
            else:
                self.count += 1
                self.others |= job
        flags = [self.wrong] * len(COLUMNS)
        if signal and not self.excused:
            j = signal.bit_length() - 1
            conditions = (True, self.count >= 1, self.count >= 2, self.others == (7 ^ signal),
                          self.others & (1 << ((j + 1) % 3)), self.others & (1 << ((j - 1) % 3)))
            for i, ready in enumerate(conditions):
                if ready:
                    flags[i] |= signal
        return "".join(map(str, flags))


class ActivityBook(Book):
    def __init__(self, rule):
        super().__init__(rule, combined)
        self.runs = []

    def put(self, phase, records):
        if not records or phase != self.phase or (self.runs and len(records) != len(self.runs)):
            raise ValueError("unexpected batch or phase")
        if phase == "start":
            if any(len(record) != 7 for record in records):
                raise ValueError("bad reading")
            self.runs = [Memory() for _ in records]
            saved = [view + state.close(self.sense(view)[3])
                     for view, state in zip(records, self.runs)]
            return self.append(saved, "ask")

        if any(len(line) != 8 for line in records):
            raise ValueError("bad record")
        saved = []
        for state, line, prior in zip(self.runs, records, self.events[-1], strict=True):
            key, view = line[0], line[1:]
            if phase == "ask":
                if key not in self.answers or view != prior[-len(COLUMNS)-7:-len(COLUMNS)]:
                    raise ValueError("this setting excludes a change on arrival")
                saved.append(line + self.answers[key] + prior[-len(COLUMNS):])
            elif phase == "see":
                if key not in "0123456789":
                    raise ValueError("missing result")
                flags = state.close(self.sense(view)[3], self.bits[prior[0]], key != prior[8])
                saved.append(line + flags)
            else:
                raise ValueError("unknown phase")
        return self.append(saved, "see" if phase == "ask" else "ask")


if __name__ == "__main__":
    journal = ActivityBook(json.loads(sys.stdin.readline()))
    for message in sys.stdin:
        operation, payload = json.loads(message)
        if operation == "finish":
            print(json.dumps(journal.finish(), separators=(",", ":")), flush=True)
            break
        print(journal.put(operation, payload), flush=True)
    else:
        raise ValueError("unexpected end")
