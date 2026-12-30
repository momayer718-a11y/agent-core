"""Precompute receiver advice for every partition of six possible handoff states."""

from itertools import combinations
import json
import sys

from policy import receive


def partitions(prefix="0"):
    if len(prefix) == 6:
        yield prefix
    else:
        for symbol in range(2 + int(max(prefix))):
            yield from partitions(prefix + str(symbol))


def compile_all(profile):
    lanes = sorted(profile["table"])
    result = {}
    for word in partitions():
        # Each possible symbol and late pair has four actual receipt
        # positions, followed by a fallback using only the symbol.
        result[word] = [receive(profile, word, symbol, late, marker)
                        for symbol in sorted(set(word))
                        for late in combinations(lanes, 2)
                        for marker in lanes + [None]]
    return result


if __name__ == "__main__":
    data = {key: compile_all(p) for key, p in json.load(sys.stdin).items()}
    print(json.dumps(data, separators=(",", ":"), sort_keys=True))
