"""Fit ordinary records and accept only messages visible at each close."""

from collections import defaultdict
import json
import sys


def fit(records):
    labels = defaultdict(set)
    samples = defaultdict(lambda: defaultdict(set))
    for s, bills, results in records:
        previous = "-"
        for w, cost, label in zip(s, bills, results, strict=True):
            samples[previous][w].add(int(cost))
            labels[w].add(label)
            previous = w
    if any(len(v) != 1 for v in labels.values()):
        raise ValueError("unstable reference")
    table = {p: {q: [sorted(values), q] for q, values in row.items()}
             for p, row in samples.items()}
    return {"old": {k: next(iter(v)) for k, v in labels.items()}, "start": "-", "table": table}


class Reader:
    """Two anonymous slots in ascending name order. No supplier labels."""

    def __init__(self, rule):
        self.states = [rule["start"], rule["start"]]
        self.feasible = [True, True]
        self.expected = [[], []]
        self.table = rule["table"]
        self.fresh = self.table[rule["start"]]

    def step(self, message):
        local, nominal, receipt = message
        for i, q in enumerate(local):
            choices, destination = self.table[self.states[i]][q]
            self.states[i] = destination
            self.expected[i].append(choices)
            if nominal not in self.fresh[q][0]:
                self.feasible[i] = False
            if receipt is not None:
                first, stop, total = receipt
                values = {0}
                for costs in self.expected[i][first:stop]:
                    values = {a+b for a in values for b in costs}
                if total not in values:
                    self.feasible[i] = False
        return ("x", "a", "b", "?")[int(self.feasible[0]) + 2*int(self.feasible[1])]


def serve():
    header = json.loads(input())
    readers = [Reader(header["rule"]) for _ in range(header["streams"])]
    print("?" * len(readers), flush=True)
    for line in sys.stdin:
        messages = json.loads(line)
        print("".join(r.step(msg) for r, msg in zip(readers, messages, strict=True)), flush=True)


if __name__ == "__main__":
    serve()
