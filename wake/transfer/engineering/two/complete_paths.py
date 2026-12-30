"""Independent small-table oracle by enumeration of possible complete inputs."""

from collections import Counter
from itertools import product
from pathlib import Path

from residue import predict

STATES = ("q2", "q10")
REQUESTS = ("take", "add")
RETURNS = ("z", "A")


def oracle(table, initial, history, query):
    # Generate complete runs first. Only then discard those contradicting any
    # visible part of the record. No possible-state propagation is used.
    ends = set()
    replies = set()
    for root in initial:
        for word in product(REQUESTS, repeat=len(history)):
            current = root
            log = []
            for x in word:
                out, current = table[current][x]
                log.append((x, out))
            if all(seen is None or seen == real
                   for event, full in zip(history, log) for seen, real in zip(event, full)):
                ends.add(current)
                replies.add(table[current][query][0])
    return {"states": sorted(ends), "outputs": sorted(replies)}


def exhaustive():
    observations = tuple(product((*REQUESTS, None), (*RETURNS, "unknown", None)))
    starts = [[STATES[0]], [STATES[1]], list(STATES)]
    counts = Counter()
    for arcs in product(tuple(product(RETURNS, STATES)), repeat=4):
        model = {s: {q: list(arcs[2 * i + j]) for j, q in enumerate(REQUESTS)}
                 for i, s in enumerate(STATES)}
        for size in range(3):
            for rows in product(observations, repeat=size):
                history = [list(item) for item in rows]
                for initial, query in product(starts, REQUESTS):
                    wanted = oracle(model, initial, history, query)
                    got = predict(model, initial, history, query)
                    if got != wanted:
                        raise ValueError(model, initial, history, query, wanted, got)
                    counts[size, len(got["states"]), len(got["outputs"])] += 1
    if counts.total() != 241152:
        raise ArithmeticError("incomplete grid")
    return "ticks,states,outputs,queries\n" + "".join(
        f"{n},{s},{y},{count}\n" for (n, s, y), count in sorted(counts.items()))


if __name__ == "__main__":
    data = exhaustive()
    Path("small_grid.csv").write_text(data, encoding="utf-8")
    print(data, end="")
