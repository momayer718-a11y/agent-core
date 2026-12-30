"""Build one public study packet from ordinary historical readings, without a wiring."""

import json
import sys

from learner import chain_masks, freeze, future_pairs, index


def packet(data):
    if type(data) is not dict or set(data) != {"history", "requests", "live"}:
        raise ValueError("expected history, requests and live")
    rows = data["history"]
    if type(rows) is not list or len(rows) not in (3, 4):
        raise ValueError("expected three or four historical transfers")
    s = len(rows)
    old = []
    visible = missing = 0
    for i, row in enumerate(rows):
        if type(row) is not list or len(row) != 3:
            raise ValueError("expected a pair and its readings")
        a, b, marks = row
        if (any(type(j) is not int or j < 0 or j > s for j in (a, b))
                or a == b or type(marks) is not str or len(marks) != s or set(marks)-set("01?")):
            raise ValueError("invalid historical transfer")
        old.append((a, b))
        for k, mark in enumerate(marks):
            if mark == "?":
                missing |= 1 << (s*i+k)
            elif mark == "1":
                visible |= 1 << (s*i+k)
    jobs = tuple(old)
    masks = chain_masks(s, jobs)
    pairs = future_pairs(s, jobs)
    queries = data["requests"]
    if type(queries) is not list or not queries:
        raise ValueError("missing requests")
    for q in queries:
        if (type(q) is not list or len(q) != 2 or any(type(i) is not int for i in q)
                or tuple(sorted(q)) not in pairs):
            raise ValueError("expected an unseen pair")
    live = data["live"]
    if (type(live) is not list or any(type(i) is not int or i < 0 or i >= s for i in live)
            or len(set(live)) != len(live)):
        raise ValueError("invalid list of live sources")
    candidates = index(s, jobs, missing).get(visible)
    rules = freeze(s, masks, missing, visible, candidates)
    return {"sources": s, "pairs": pairs, "requests": queries, "tokens": rules,
            "books": [list(range(len(rules)))], "available": sum(1 << i for i in live)}


if __name__ == "__main__":
    json.dump(packet(json.load(sys.stdin)), sys.stdout, separators=(",", ":"))
