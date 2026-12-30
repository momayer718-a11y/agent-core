"""Freeze a table from old returns and scopes from visible start/exit records only."""

import hashlib
import itertools
import json
import sys

METHODS = ("both", "fixed1", "fixed2", "gone", "live", "onsite")


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(encode(data).encode()).hexdigest()


def freeze(old_rows):
    outcomes = {}
    for port, outcome in old_rows:
        outcomes.setdefault(port, set()).add(outcome)
    old = {p: next(iter(res)) if len(res) == 1 else None for p, res in outcomes.items()}
    ports = sorted(old)
    rules = {}
    for a, b in itertools.combinations(ports, 2):
        for departed in (a, b):
            visible = {"starts": [a, b], "exited": [departed]}
            rules[encode(visible)] = {
                "live": [p for p in (a, b) if p != departed],
                "gone": [departed], "both": [a, b],
                "fixed1": ports[:1], "fixed2": ports[:2],
            }
    return {"old": old, "version": digest(old), "scopes": rules}


def scope(packet, visible):
    return {"signals": visible, "version": packet["version"],
            "ranges": packet["scopes"][encode(visible)]}


def predict(packet, bound, query, tick):
    """The onsite arm emits its decision only after this query is known."""
    signals = bound["signals"]
    fingerprint = digest([signals, query])
    rows = []
    for method in METHODS:
        if method == "onsite":
            hold = query in signals["starts"] and query not in signals["exited"]
        else:
            hold = query in bound["ranges"][method]
        rows.append({"op": "predict", "id": method + "." + str(tick), "tick": tick,
                     "query": query, "version": bound["version"], "input": fingerprint,
                     "proposal": packet["old"][query], "hold": hold})
    return rows


if __name__ == "__main__":
    print(encode(freeze(json.load(sys.stdin))))
