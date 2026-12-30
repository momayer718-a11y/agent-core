"""Fit finite transition tables solely from a fixed archive of finished work."""

import csv
from io import StringIO
from itertools import product
import json
import sys


def strings(max_length):
    return ["".join(chars) for n in range(max_length + 1)
            for chars in product("xy", repeat=n)]


def fit(observations, limit):
    """Try short continuations first. Retain failed fits for review."""
    full = strings(limit)
    if set(full) != observations.keys():
        raise ValueError("incomplete archive")
    log = []
    for depth in range(limit):
        tails = strings(depth)
        ids = {}
        state = {}
        for prefix in strings(limit - depth):
            signature = tuple(observations[prefix + tail] for tail in tails)
            state[prefix] = ids.setdefault(signature, len(ids))

        nodes = [[int(sig[0]), None, None] for sig in ids]
        first = {}
        ambiguous = set()
        witness = ""
        for prefix in strings(limit - depth - 1):
            src = state[prefix]
            for k, mark in enumerate("xy", 1):
                dst = state[prefix + mark]
                if nodes[src][k] is None:
                    nodes[src][k] = dst
                    first[src, mark] = prefix or "-"
                elif nodes[src][k] != dst:
                    ambiguous.add((src, mark))
                    if not witness:
                        witness = f"{first[src, mark]}|{prefix or '-'}|{mark}"

        missing = sum(row[1:].count(None) for row in nodes)
        misses = None
        if not ambiguous and not missing:
            misses = 0
            for word in full:
                current = state[""]
                for mark in word:
                    current = nodes[current][1 if mark == "x" else 2]
                misses += str(nodes[current][0]) != observations[word]
        log.append([depth, len(nodes), len(ambiguous), missing, misses, witness])
        if misses == 0:
            return {"start": state[""], "nodes": nodes}, log
    return None, log


def compile_archive(text, limit=8):
    records = csv.reader(StringIO(text))
    if next(records, None) != ["layout", "word", "imprint"]:
        raise ValueError("bad heading")
    groups = {}
    for layout, word, imprint in records:
        if (len(layout) != 4 or set(layout) - set("01") or
                len(word) > limit or set(word) - set("xy") or imprint not in ("0", "1")):
            raise ValueError("bad observation")
        seen = groups.setdefault(layout, {})
        if word in seen:
            raise ValueError("duplicate record" if seen[word] == imprint
                             else "contradictory records")
        seen[word] = imprint
    if not groups:
        raise ValueError("empty archive")
    rules = {}
    log = [["layout", "depth", "states", "ambiguous_arcs", "missing_arcs",
            "replay_errors", "prefixes_and_mark"]]
    for layout in sorted(groups):
        rule, attempts = fit(groups[layout], limit)
        log.extend([[layout, *row] for row in attempts])
        rules[layout] = rule
    return rules, log


def frozen(rules):
    return json.dumps(rules, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    try:
        print(frozen(compile_archive(sys.stdin.read())[0]), end="")
    except ValueError as exc:
        raise SystemExit(f"unresolved: {exc}") from None
