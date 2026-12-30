"""Learn from routine records. The recorder calls this on one public reading."""

import csv
from functools import cache
from io import StringIO
import json

if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from envelope import bounds, breaches


def unpack(names, text):
    if type(text) is not str or len(text) != len(names) or set(text) - set("0123456789"):
        raise ValueError("bad reading")
    return dict(zip(names, map(int, text), strict=True))


def fit(names, observations):
    if not names or len(set(names)) != len(names):
        raise ValueError("distinct channels required")
    history = []
    changes = {key: set() for key in names}
    replies = {}
    for before, query, answer, after in observations:
        left, right = unpack(names, before), unpack(names, after)
        history.extend([left, right])
        replies.setdefault(query, set()).add(answer)
        for key in names:
            if left[key] != right[key]:
                changes[key].add(query)
    if not replies or any(len(group) != 1 for group in replies.values()):
        raise ValueError("old answers absent or inconsistent")
    return {
        "channels": names,
        "answers": {key: next(iter(group)) for key, group in sorted(replies.items())},
        "changed_by": {key: sorted(group) for key, group in changes.items()},
        "profile": bounds(history),
    }


def freeze(text, channels):
    reader = csv.reader(StringIO(text))
    if next(reader, []) != ["world", "before", "query", "outcome", "after"]:
        raise ValueError("unexpected archive heading")
    groups = {}
    for world, *record in reader:
        groups.setdefault(world, []).append(record)
    return {world: fit(channels, records) for world, records in groups.items()}


def serialize(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n"


def owner(rule, keys):
    routes = rule["changed_by"]
    queries = sorted(rule["answers"])
    owners = {q for key in keys for q in routes[key]}
    if len(owners) != 1 or any(not routes[key] for key in keys):
        return 0
    return 1 << queries.index(next(iter(owners)))


def build(rule):
    positions = {tuple(row["channels"]): owner(rule, row["channels"]) for row in rule["profile"]}

    @cache
    def sense(view):
        row = unpack(rule["channels"], view)
        single = paired = 0
        for keys in breaches(rule["profile"], row):
            bit = positions[tuple(keys)]
            paired |= bit
            if len(keys) == 1:
                single |= bit
        return single, paired

    return sense


if __name__ == "__main__":
    from ledger import serve

    serve(build)
