"""Isolated frozen-rule reader. No local imports, filesystem reads or learning.

A question is (current port, set of earlier ports as an integer bit mask).
A plus is a new install, minus means present and ? means undecided.
"""

import json
import sys

METHODS = ("current", "context", "joined", "model")


def answer(method: str, field, earlier: int) -> str:
    if method == "current":
        return field
    if method == "context":
        free, busy = field
        new = any(earlier & allowed == earlier for allowed in free)
        old = any(earlier & required == required for required in busy)
        return "?" if new == old else "+" if new else "-"
    if method == "joined":
        return "-" if earlier & field else "+"
    if method == "model":
        possible = {"-" if earlier & mask else "+" for mask in field}
        return possible.pop() if len(possible) == 1 else "?"
    raise ValueError("unknown method")


def project(rule: list, method: str) -> list:
    """Send a method only the fields it needs. Keep model results separate."""
    index = METHODS.index(method)
    return [(vote, [free, busy], joined, possible)[index]
            for vote, free, busy, joined, possible in rule]


def predict(rules: list, queries: list, method: str | None = None) -> list:
    if method is not None:
        return [[answer(method, rule[p], earlier) for p, earlier in queries] for rule in rules]
    # Convenience for replaying the public combined packet in one invocation.
    views = [predict([project(rule, m) for rule in rules], queries, m) for m in METHODS]
    return [["".join(row) for row in zip(*group)] for group in zip(*views)]


if __name__ == "__main__":
    print(json.dumps(predict(**json.load(sys.stdin)), separators=(",", ":")))
