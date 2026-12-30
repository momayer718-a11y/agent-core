"""Prediction worker. It receives a fitted rule, observed replies and the new request."""

import json
import sys


def decide(rule, prefix, u, delta=None):
    """One digit, or ? if an active port or a possible filling disagrees."""
    if not u:
        return "0"
    if (u & 2 and not rule["in"]) or (u & 1 and not rule["out"]):
        return "?"
    if "?" in prefix:
        choices = {None: "0123", 0: "03", 1: "2", -1: "1"}[delta]
        possible = {decide(rule, prefix.replace("?", v), u) for v in choices}
        return possible.pop() if len(possible) == 1 else "?"
    net = prefix.count("2") - prefix.count("1")
    answer = 0
    for bit, name, sign in ((2, "in", 1), (1, "out", -1)):
        if not u & bit:
            continue
        vote = None
        for a, d, lower, upper in rule[name]:
            incoming = prefix[len(prefix) - min(a, len(prefix)):]
            outgoing = prefix[len(prefix) - min(d, len(prefix)):]
            value = sign * (net - incoming.count("2") - incoming.count("3")
                            + outgoing.count("1") + outgoing.count("3"))
            if lower < value < upper:
                return "?"
            yes = value <= lower
            if vote is not None and vote != yes:
                return "?"
            vote = yes
        if vote:
            answer += bit
    return str(answer)


def predict_batch(rule, rows):
    if isinstance(rule, str):
        return "".join(rule[u] for _, u, _ in rows)
    return "".join(decide(rule, *row) for row in rows)


if __name__ == "__main__":
    for message in sys.stdin:
        print(predict_batch(*json.loads(message)), flush=True)
