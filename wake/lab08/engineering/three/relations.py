"""Two extensions fitted to the same old observations as the interval rules."""

import csv
from functools import cache
from io import StringIO
from itertools import combinations

if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from watcher import build, fit, owner, unpack


def fit_pairs(names, observations):
    rule = fit(names, observations)
    samples = [unpack(names, s) for before, _, _, after in observations for s in (before, after)]
    relations = []
    for a, b in combinations(sorted(names), 2):
        bit = owner(rule, (a, b))
        if not bit:
            continue
        pairs = sorted({(s[a], s[b]) for s in samples})
        eqs = []
        for sign in (-1, 1):
            values = {x + sign * y for x, y in pairs}
            if len(values) == 1:
                eqs.append([sign, next(iter(values))])
        relations.append(dict(keys=[a, b], equations=eqs, seen=[list(p) for p in pairs]))
    rule["relations"] = relations
    return rule


def learn(text, names, transform):
    stream = csv.reader(StringIO(text))
    if next(stream, None) != ["world", "before", "query", "outcome", "after"]:
        raise ValueError("bad archive")
    groups = {}
    for world, before, q, returned, after in stream:
        row = (transform(before), q, returned, transform(after))
        groups.setdefault(world, []).append(row)
    return {name: fit_pairs(names, items) for name, items in sorted(groups.items())}


def combined(rule):
    basic = build(rule)
    pairs = []
    for relation in rule["relations"]:
        keys = relation["keys"]
        seen = {tuple(pair) for pair in relation["seen"]}
        pairs.append((*keys, owner(rule, keys), relation["equations"], seen))

    @cache
    def sense(view):
        row = unpack(rule["channels"], view)
        signed = support = 0
        for a, b, bit, eqs, seen in pairs:
            x, y = row[a], row[b]
            if any(x + sign * y != value for sign, value in eqs):
                signed |= bit
            if (x, y) not in seen:
                support |= bit
        return *basic(view), signed, support

    return sense


if __name__ == "__main__":
    from ledger import serve

    serve(combined)
