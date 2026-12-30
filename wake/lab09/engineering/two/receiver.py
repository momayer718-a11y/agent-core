"""Standalone read planner for the study. Read a frozen JSON packet on stdin.

The packet has s sources numbered from zero. Each bit set means one source.
A zero answer means unresolved. No actual receipt is read and nothing is sent.
"""

from itertools import combinations
import json
import sys

METHODS = ("current", "zero", "cuts", "singles", "joint")


def first(mask):
    return mask & -mask


def from_bounds(required, possible, live):
    if required:
        return first(required & live)
    return possible if possible & live == possible else 0


def order(s):
    return [sum(1 << k for k in group) for n in range(1, s+1)
            for group in combinations(range(s), n)]


def prepare(s, token):
    """Five read decisions for every currently available source set."""
    full = (1 << s)-1
    guess, low, high, certain, possible, minimal = token
    if (not minimal or not high or not possible
            or any(type(v) is not int or not 0 <= v <= full for v in token[:5])
            or any(type(v) is not int or not 1 <= v <= full for v in minimal)
            or low & ~high or certain & ~possible):
        raise ValueError("invalid rule")
    covers = [r for r in order(s) if all(r & p for p in minimal)]
    return [(full if live == full else 0, first(guess & live),
             from_bounds(low, high, live), from_bounds(certain, possible, live),
             next((r for r in covers if r & live == r), 0))
            for live in range(1 << s)]


def dispatch(packet):
    """Batch identical tokens once. Select columns in the new request order."""
    s = packet["sources"]
    if type(s) is not int or s not in (3, 4):
        raise ValueError("unsupported study size")
    pairs = [tuple(p) for p in packet["pairs"]]
    selected = [pairs.index(tuple(sorted(q))) for q in packet["requests"]]
    table = [prepare(s, token) for token in packet["tokens"]]
    answers = []
    for book in packet["books"]:
        if (len(book) != len(pairs)
                or any(type(i) is not int or not 0 <= i < len(table) for i in book)):
            raise ValueError("invalid book")
        answers.append([book[i] for i in selected])
    return {"methods": METHODS, "table": table, "answers": answers}


def recommend(packet):
    """Decode the joint read suggestion for one book. Empty means unresolved."""
    s, live = packet["sources"], packet["available"]
    result = dispatch(packet)
    if type(live) is not int or not 0 <= live < 1 << s or len(result["answers"]) != 1:
        raise ValueError("expected a live mask and one book")
    items = []
    for query, token in zip(packet["requests"], result["answers"][0], strict=True):
        chosen = result["table"][token][live][-1]
        items.append({"request": query, "state": "check" if chosen else "unresolved",
                      "read": [i for i in range(s) if chosen >> i & 1]})
    return items


if __name__ == "__main__":
    data = json.load(sys.stdin)
    reply = recommend(data) if "available" in data else dispatch(data)
    json.dump(reply, sys.stdout, separators=(",", ":"))
    print()
