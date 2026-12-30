"""Observer process. Its inputs are the legacy tables and staged public events."""

import json
import sys

from cadence import overdue

MASKS = ("wall", "unknown", "learn_loop", "learn_bath", "capacity", "after")


def mask(names):
    return sum(1 << "ABC".index(v) for v in names)


class Memory:
    def __init__(self, models):
        self.reference = models["loop"]["intervals"]
        self.old = models["loop"]["colors"]
        self.rules = [models[origin]["expected"] for origin in ("loop", "bath")]
        self.live = {v: [] for v in "ABC"}
        self.count = [0, 0, 0]
        self.holds = [0, 0]
        self.after = 0
        self.t = 0

    def before(self):
        status = overdue(self.reference, self.live, self.t)
        full = sum(1 << j for j, n in enumerate(self.count) if n >= 3)
        return (mask(status["late"]), mask(status["unknown"]), *self.holds, full, self.after)

    def at_query(self, query):
        return self.old[query] + str(int(self.count["ABC".index(query)] >= 3))

    def observe(self, query, data):
        color, clear = data[0], int(data[1])
        for i, name in enumerate("ABC"):
            bit = 1 << i
            if clear & bit:
                self.live[name].append(self.t)
                self.count[i] = 0
                for j in range(len(self.rules)):
                    self.holds[j] &= ~bit
            else:
                key = ("1" if self.count[i] else "0") + ("1" if query == name else "0")
                for j, rule in enumerate(self.rules):
                    if key in rule[name]:
                        self.holds[j] |= bit
                self.count[i] += name == query
        if self.old[query] != "?" and color != "?" and color != self.old[query]:
            self.after |= mask(query)
        self.t += 1


def serve(memory, width):
    models = json.loads(sys.stdin.readline())
    phase = "new"
    for raw in sys.stdin:
        op, body = raw[0], raw[1:].rstrip("\n")
        if op == "N" and phase in ("new", "pre"):
            states = [memory(models) for _ in range(int(body))]
            phase, answer = "pre", "ok"
        elif op == "P" and phase == "pre" and not body:
            answer = "".join("".join(map(str, state.before())) for state in states)
            phase = "request"
        elif op == "Q" and phase == "request":
            requests = body
            answer = "".join(m.at_query(x) for m, x in zip(states, body, strict=True))
            phase = "feedback"
        elif op == "R" and phase == "feedback" and len(body) == width * len(states):
            for i, (state, query) in enumerate(zip(states, requests, strict=True)):
                state.observe(query, body[width*i:width*(i+1)])
            phase, answer = "pre", "ok"
        else:
            raise ValueError("out-of-order exchange")
        print(answer, flush=True)
    if phase not in ("pre", "new"):
        raise ValueError("incomplete run")


if __name__ == "__main__":
    serve(Memory, 2)
