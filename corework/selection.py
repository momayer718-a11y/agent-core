"""Select among subsets of three previous requests and three previous replies.

Scores concern recorded positions, not independent runs. This is a finite
search on an explicitly supplied early/validation split. Its ranking is fixed
before the next episode. No part of this module evaluates actions or grants.
"""

from collections import Counter, defaultdict

from .contract import fields, identifier, positive, require
from .learner import _pairs


def _padding(pad):
    require(type(pad) is list and len(pad) == 2, "expected a reset request and response")
    return tuple(identifier(x) for x in pad)


def _features(past, pad):
    back = list(reversed(past[-3:]))
    back.extend([pad] * (3 - len(back)))
    return tuple(pair[k] for k in (0, 1) for pair in back)


def _columns(mask):
    return [i for i in range(6) if mask & (1 << i)]


def _key(x, columns):
    return (x[0],) + tuple(x[1 + i] for i in columns)


def _table(rows, columns):
    seen = defaultdict(Counter)
    for x, y in rows:
        seen[_key(x, columns)][y] += 1
    return seen


def _advice(counts):
    if len(counts) == 1:
        answer, support = next(iter(counts.items()))
        if support >= 2:
            return answer
    return None


def select(episodes, split, pad):
    """Choose on whole held-back episodes, then tabulate all early observations."""
    reset = _padding(pad)
    require(
        type(episodes) is list and positive(split) < len(episodes),
        "need two nonempty partitions",
    )
    names = set()
    rows = []
    for index, episode in enumerate(episodes):
        fields(episode, "run", "steps")
        name = identifier(episode["run"])
        require(name not in names, "duplicate run")
        names.add(name)
        pairs = _pairs(episode["steps"], allow_empty=False)
        if index == split:
            boundary = len(rows)
        for i, (q, y) in enumerate(pairs):
            rows.append(((q,) + _features(pairs[max(0, i - 3) : i], reset), y))

    def rank(mask):
        columns = _columns(mask)
        table = _table(rows[:boundary], columns)
        good = bad = 0
        for x, y in rows[boundary:]:
            v = _advice(table.get(_key(x, columns), {}))
            if v is not None:
                if v == y:
                    good += 1
                else:
                    bad += 1
        return bad, -good, len(columns), mask

    bad, negative, _, winner = min(rank(mask) for mask in range(64))
    columns = _columns(winner)
    table = _table(rows, columns)
    return {
        "schema": "columns-1",
        "mask": winner,
        "pad": list(reset),
        "runs": len(episodes),
        "split": split,
        "positions": len(rows),
        "validation": {
            "right": -negative,
            "wrong": bad,
            "held": len(rows) - boundary + negative - bad,
        },
        "rules": [
            {"key": list(k), "support": dict(sorted(counts.items()))}
            for k, counts in sorted(table.items())
        ],
    }


class Selected:
    """Read the chosen cells only. Missing observations are never reset padding."""

    def __init__(self, model):
        fields(
            model, "schema", "mask", "pad", "runs", "split", "positions", "validation", "rules"
        )
        require(model["schema"] == "columns-1", "unknown selection schema")
        require(type(model["mask"]) is int and 0 <= model["mask"] < 64, "bad column mask")
        self.columns = _columns(model["mask"])
        self.reset = _padding(model["pad"])
        require(
            positive(model["split"]) < positive(model["runs"]) <= positive(model["positions"]),
            "bad split",
        )
        counts = model["validation"]
        fields(counts, "right", "wrong", "held")
        require(
            all(type(v) is int and v >= 0 for v in counts.values())
            and model["runs"] - model["split"]
            <= sum(counts.values())
            <= model["positions"] - model["split"],
            "invalid selection counts",
        )
        self.table = {}
        total = 0
        require(type(model["rules"]) is list and model["rules"], "empty table")
        for row in model["rules"]:
            fields(row, "key", "support")
            key = row["key"]
            require(
                type(key) is list and len(key) == 1 + len(self.columns), "invalid selected row"
            )
            k = tuple(identifier(x) for x in key)
            require(k not in self.table, "duplicate selected row")
            support = row["support"]
            require(type(support) is dict and support, "empty observed counts")
            self.table[k] = {identifier(y): positive(n) for y, n in support.items()}
            total += sum(support.values())
        require(total == model["positions"], "wrong total observations")

    def predict(self, history, query, *, start=False):
        require(type(start) is bool and type(history) is list, "invalid observation history")
        for pair in history:
            require(type(pair) is list and len(pair) == 2, "expected an observation pair")
            for cell in pair:
                if cell is not None:
                    identifier(cell)
        recent = _features(history, self.reset if start else (None, None))
        key = _key((identifier(query),) + recent, self.columns)
        found = self.table.get(key, {})
        answer = _advice(found)
        if None in key:
            reason = "missing_cell"
        elif not found:
            reason = "unseen"
        elif len(found) > 1:
            reason = "ambiguous"
        elif answer is None:
            reason = "insufficient"
        else:
            reason = "observed_agreement"
        return {
            "advisory": True,
            "output": answer,
            "reason": reason,
            "support": dict(found),
            "columns": list(self.columns),
        }
