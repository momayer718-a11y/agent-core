"""Held-out synthetic service. An isolated reader must answer before each removal."""

from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ARMS = {
    "current": "now", "guess": "lex", "after": "cold", "parity": "parity",
    "pair": "pair", "full": "full", "flip": "pair", "drift": "pair", "brake": "guard",
}
EXTRA = ("L", "Z")


def check(value, reason):
    if not value:
        raise AssertionError(reason)


class Wire:
    """One fresh program per arm. Rows inside a batch are independent instances."""

    def __init__(self):
        self.worker = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", str(HERE / "learner.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="ascii",
        )

    def send(self, op, value):
        self.worker.stdin.write(json.dumps([op, value], separators=(",", ":")) + "\n")

    def ask(self, additions, count):
        self.send("ask", additions)
        self.worker.stdin.flush()
        guesses = json.loads(self.worker.stdout.readline())
        check(len(guesses) == count, "response length")
        return guesses

    def close(self):
        self.worker.stdin.close()
        self.worker.stdout.close()
        check(self.worker.wait(timeout=60) == 0, "worker failed")


def rhythm(size):
    # Each of the two arrivals has a count of earlier service opportunities.
    # Before the first arrival no more than size may have left. Before the
    # second, at most size + 1. Equality permits an empty line.
    for a in range(size + 1):
        for b in range(a, size + 2):
            yield a, b


def handoffs(size, rule, arm):
    from learner import encode
    bag = ["M" + str(i) for i in range(size)]
    histories, notes = [], []
    for sequence in permutations(bag):
        views = [sorted(sequence[:i]) for i in range(1, size + 1)]
        memory = encode(rule, ARMS[arm], views)
        if arm == "flip":
            memory ^= 1
        histories.append(sequence)
        notes.append(memory)
    public_rule = [] if arm in ("current", "guess") else rule
    return [public_rule, ARMS[arm], bag, notes], histories


def compare(wire, tag, side, rule, arm, size, errors):
    opening, histories = handoffs(size, rule, arm)
    if arm in ("drift", "brake"):
        side = -1 if side == 0 else 0
    distribution, early = Counter(), Counter()
    count = len(histories)
    totals = [0, 0, 0]
    for a, b in rhythm(size):
        for names in permutations(EXTRA):
            queues = [list(previous) for previous in histories]
            scores = [[0, 0, 0] for _ in histories]
            wire.send("start", opening)
            for tick in range(size + 2):
                additions = [k for t, k in zip((a, b), names) if t == tick]
                # Nothing about this service outcome has been sent.
                choices = wire.ask(additions, count)
                actual = []
                for i, (queue, proposed) in enumerate(zip(queues, choices)):
                    queue.extend(additions)
                    taken = queue.pop(side)
                    actual.append([taken])
                    bucket = 2 if proposed is None else int(proposed != taken)
                    if bucket == 1 and arm not in errors:
                        errors[arm] = dict(training=tag, start=list(histories[i]), step=tick + 1,
                                           additions=[a, b], order=list(names),
                                           pending=sorted(queue + [taken]), guess=proposed, actual=taken)
                    scores[i][bucket] += 1
                    totals[bucket] += 1
                wire.send("reveal", actual)
            check(not any(queues), "incomplete history")
            distribution.update("%d/%d/%d" % tuple(item) for item in scores)
            if a <= size - 3:
                early.update(str(item[1]) for item in scores)
    return {"n": size, "trained": tag, "arm": arm, "traces": sum(distribution.values()),
            "scores": totals, "per_trace": dict(distribution), "early_errors": dict(early)}


def batch(wire, side, rule, arm, merged):
    opening, histories = handoffs(4, rule, arm)
    wire.send("start", opening)
    queues = [list(history) for history in histories]
    front = [q.pop(side) for q in queues]
    second = [q.pop(side) for q in queues]
    if merged:
        wire.send("reveal", [sorted(row) for row in zip(front, second)])
    else:
        wire.send("reveal", [[k] for k in front])
        wire.send("reveal", [[k] for k in second])
    totals = [0, 0, 0]
    for _ in range(2):
        proposed = wire.ask([], len(queues))
        actual = []
        for q, result in zip(queues, proposed):
            taken = q.pop(side)
            actual.append([taken])
            totals[2 if result is None else int(result != taken)] += 1
        wire.send("reveal", actual)
    return totals


def certain(orders, codes, positions, unordered):
    # Count only answers forced by every compatible permutation.
    counts = [0] * len(orders)
    for index in positions:
        lookup = {}
        for i, order in enumerate(orders):
            observed = order[:index]
            if unordered:
                observed = tuple(sorted(observed[:2])) + observed[2:]
            lookup.setdefault((observed, codes[i]), []).append(i)
        for group in lookup.values():
            if len({orders[j][index] for j in group}) == 1:
                for j in group:
                    counts[j] += 1
    return counts


def books():
    three = list(permutations(range(3)))
    four = list(permutations(range(4)))
    short, normal, combined = Counter(), Counter(), Counter()
    for mask in range(1 << len(three)):
        codes = [mask >> i & 1 for i in range(len(three))]
        scores = certain(three, codes, range(3), False)
        short[f"{min(scores)}/{sum(scores)}"] += 1
    for mask in range(1 << (len(four)//2)):
        codes = [(mask >> (i//2) & 1) ^ (i % 2) for i in range(len(four))]
        for merged, hist in ((False, normal), (True, combined)):
            scores = certain(four, codes, (2, 3), merged)
            hist[sum(scores)] += 1
    return {"all_three": dict(short), "separate_four": {str(k):v for k,v in normal.items()},
            "merged_four": {str(k):v for k,v in combined.items()}}


def run():
    rules = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))["training"]
    totals, pairs, fail = [], [], {}
    for arm in ARMS:
        wire = Wire()
        try:
            for tag, side in (("A", 0), ("B", -1)):
                rule = rules[tag]["frozen"]
                for size in range(2, 7):
                    totals.append(compare(wire, tag, side, rule, arm, size, fail))
                if arm in ("after", "pair", "parity", "full"):
                    pairs.append(dict(arm=arm, trained=tag,
                                      separate=batch(wire, side, rule, arm, False),
                                      merged=batch(wire, side, rule, arm, True)))
        finally:
            wire.close()
    return {"regular": totals, "batch": pairs, "first_errors": fail, "codes": books()}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
