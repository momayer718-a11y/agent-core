"""Learn a read-only table of the shortest uncontradicted observed suffixes.

A row describes agreement among observed runs, never a permission or a proof of
the mechanism. A run is a caller-declared episode starting at a real reset.
"""

from collections import defaultdict

from .contract import fields, identifier, positive, require


def _pairs(steps, *, allow_empty):
    require(type(steps) is list and (steps or allow_empty), "expected request/response pairs")
    pairs = []
    for step in steps:
        require(type(step) is list and len(step) == 2, "bad request/response pair")
        pairs.append((identifier(step[0]), identifier(step[1])))
    return tuple(pairs)


def _depth(n):
    require(type(n) is int and 0 <= n <= 32, "history depth must be 0..32")
    return n


def _keys(query, history, start, depth):
    yield query, False, ()
    size = len(history)
    for n in range(1, min(depth, size) + 1):
        yield query, False, history[-n:]
    if start and size < depth:
        yield query, True, history


def _parent(key):
    query, start, past = key
    return query, False, past if start else past[1:]


def fit(episodes, depth=6, min_runs=2):
    """Compile a table from ordinary completed episodes. Do not fill unseen rows."""
    _depth(depth)
    positive(min_runs)
    require(type(episodes) is list and episodes, "no episodes")
    names = set()
    observations = defaultdict(lambda: defaultdict(set))
    for episode in episodes:
        fields(episode, "run", "steps")
        run = identifier(episode["run"])
        require(run not in names, "duplicate run")
        names.add(run)
        pairs = _pairs(episode["steps"], allow_empty=False)
        for pos, (request, response) in enumerate(pairs):
            # Do not include the current response or any following step in the key.
            window = pairs[max(0, pos - depth) : pos]
            for key in _keys(request, window, True, depth):
                observations[key][response].add(run)

    # Once a shorter context already has a unique response, no finer match
    # can contradict it or gain support. Keep all disagreements reached.
    rules = []
    for key in sorted(observations):
        query, beginning, past = key
        if (beginning or past) and len(observations[_parent(key)]) == 1:
            continue
        counts = {y: len(voters) for y, voters in sorted(observations[key].items())}
        rules.append(
            {
                "query": query,
                "start": beginning,
                "past": [list(x) for x in past],
                "support": counts,
            }
        )
    return {
        "schema": "suffix-1",
        "depth": depth,
        "min_runs": min_runs,
        "runs": len(names),
        "rules": rules,
    }


class Predictor:
    """A portable data table, with no dynamic code or access to training runs."""

    def __init__(self, model):
        fields(model, "schema", "depth", "min_runs", "runs", "rules")
        require(model["schema"] == "suffix-1", "unsupported prediction table")
        self.depth = _depth(model["depth"])
        self.minimum = positive(model["min_runs"])
        runs = positive(model["runs"])
        require(type(model["rules"]) is list and model["rules"], "empty prediction table")
        self.table = {}
        for row in model["rules"]:
            fields(row, "query", "start", "past", "support")
            past = _pairs(row["past"], allow_empty=True)
            start = row["start"]
            require(
                type(start) is bool and len(past) + start <= self.depth,
                "invalid history length",
            )
            key = (identifier(row["query"]), start, past)
            require(key not in self.table, "duplicate rule")
            counts = row["support"]
            require(type(counts) is dict and counts, "missing support counts")
            for answer, n in counts.items():
                identifier(answer)
                require(positive(n) <= runs, "impossible support count")
            self.table[key] = dict(counts)
        for key, counts in self.table.items():
            if not (key[1] or key[2]):
                continue
            parent = self.table.get(_parent(key), {})
            require(
                len(parent) > 1 and all(parent.get(y, 0) >= n for y, n in counts.items()),
                "inconsistent rule ancestry",
            )

    def predict(self, history, query, *, start=False):
        """Predict one symbol or abstain. 'start' means history starts at reset."""
        require(type(start) is bool, "start must be boolean")
        pairs = _pairs(history, allow_empty=True)
        last = None
        for key in _keys(identifier(query), pairs, start, self.depth):
            counts = self.table.get(key)
            if counts is None:
                break
            last = key, counts
            if len(counts) == 1:
                break
        answer = None
        if last is None:
            reason, counts, width = "unseen", {}, None
        else:
            key, counts = last
            width = len(key[2]) + int(key[1])
            if len(counts) > 1:
                reason = "ambiguous"
            elif next(iter(counts.values())) < self.minimum:
                reason = "insufficient"
            else:
                answer = next(iter(counts))
                reason = "observed_agreement"
        return {
            "advisory": True,
            "output": answer,
            "reason": reason,
            "depth": width,
            "support": dict(counts),
        }
