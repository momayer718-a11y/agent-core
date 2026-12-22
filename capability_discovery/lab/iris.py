"""Calibrate one-shot readers by distinguishing rival decoders within a batch."""

from collections import defaultdict
from itertools import combinations
from typing import NamedTuple


class _Reader(NamedTuple):
    action: str
    zero: tuple[int, ...]
    one: tuple[int, ...]

    def decode(self, value):
        if value in self.zero:
            return 0
        if value in self.one:
            return 1
        return None

    def predict(self, row):
        return self.decode(row["frame"].get(self.action))

    def binary_code(self):
        if len(self.zero) == len(self.one) == 1:
            return self.zero[0] > self.one[0]
        return None


def _alternatives(rows):
    """Prefer two distinct, jointly varying binary channels when present."""
    values = defaultdict(set)
    for row in rows:
        for key, val in row["frame"].items():
            values[key].add(val)
    # A constant on inactive channels can also indicate an unavailable reading.
    blanks = {next(iter(v)) for v in values.values() if len(v) == 1}
    binary, wider = [], []
    for action in sorted(values):
        vals = values[action]
        if len(vals) in (3, 5) and len(blanks) == 1:
            vals = vals - blanks
        if len(vals) not in (2, 4):
            continue
        dest = binary if len(vals) == 2 else wider
        for zero in combinations(sorted(vals), len(vals) // 2):
            one = tuple(sorted(vals.difference(zero)))
            dest.append(_Reader(action, zero, one))

    def pairs(readers):
        decoded = {d: tuple(d.predict(r) for r in rows) for d in readers}
        return [
            (a, b)
            for a in readers
            for b in readers
            if len(
                {
                    (x, y)
                    for x, y in zip(decoded[a], decoded[b])
                    if x is not None and y is not None
                }
            )
            == 4
        ]

    return pairs(binary) or pairs(binary + wider)


def _signature(pair):
    return tuple(r.binary_code() for r in pair)


def _best_probe(rows, options, preferred, asked):
    """Bisect the remaining models. Break ties by testing a shared code."""
    best = None
    for i, row in rows:
        if i in asked:
            continue
        goal = row["goal"]
        predictions = {p[goal]: p[goal].predict(row) for p in options}

        def split(pairs, predictions=predictions, goal=goal):
            guesses = [predictions[p[goal]] for p in pairs]
            return min(guesses.count(0), guesses.count(1))

        gain = split(options)
        if not gain:
            continue
        # Prefer a controlled contrast over changing several channels at once.
        distance = min(
            (
                sum(other["frame"].get(k) != v for k, v in row["frame"].items())
                for j, other in rows
                if j in asked and other["goal"] == goal
            ),
            default=0,
        )
        score = (gain, split(preferred), -goal, -distance, -i)
        if best is None or score > best[0]:
            best = (score, i)
    return None if best is None else best[1]


def calibrate(history, pool, ask, limit):
    """Keep all state local. The returned closure captures only selected decoders."""
    groups = defaultdict(list)
    for i, row in enumerate(pool):
        groups[row["cue"]].append((i, row))
    models = {
        cue: _alternatives([row for _, row in rows]) for cue, rows in groups.items()
    }
    asked = {}
    # Historical labels can suggest shared code polarities without identifying
    # the wiring. They never remove candidates from the current version space.
    old = defaultdict(list)
    for row in history:
        old[row["cue"]].append(row)
    priors = {}
    for cue, options in models.items():
        if not old.get(cue):
            continue
        matches = {
            _signature(p)
            for p in options
            if all(p[r["goal"]].predict(r) == r["label"] for r in old[cue])
        }
        if len(matches) == 1 and None not in next(iter(matches)):
            priors[cue] = next(iter(matches))

    def shared_code():
        codes = [
            _signature(options[0])
            for options in models.values()
            if len(options) == 1 and None not in _signature(options[0])
        ]
        if len(codes) >= 2 and len(set(codes)) == 1:
            return codes[0]
        return None

    def probe(cue, i):
        row = pool[i]
        answer = asked[i] = ask(i)
        models[cue] = [
            p for p in models[cue] if p[row["goal"]].predict(row) in (answer, None)
        ]

    def identify(cue, budget, code):
        until = min(limit, len(asked) + budget)
        while len(asked) < until and len(models[cue]) > 1:
            options = models[cue]
            preferred = [p for p in options if _signature(p) == code]
            i = _best_probe(groups[cue], options, preferred, asked)
            if i is None:
                break
            probe(cue, i)

    # Resolve simpler groups first. Once two independent calibrations agree,
    # leave each compatible group one discriminating probe if funds are tight.
    order = sorted(
        (c for c in models if models[c]),
        key=lambda c: (len(models[c]), -len(groups[c]), c),
    )
    for n, cue in enumerate(order):
        remaining = limit - len(asked)
        if remaining <= 0:
            break
        code = shared_code()
        reserve = 0
        if code is not None and sum(_signature(p) == code for p in models[cue]) == 2:
            reserve = min(remaining - 1, len(order) - n - 1)
        identify(
            cue, remaining - reserve, code if code is not None else priors.get(cue)
        )

    for cue in order:
        if len(asked) >= limit:
            break
        identify(cue, limit - len(asked), shared_code())

    # Surplus probes challenge the least-tested goal on a new reading.
    contradicted = False
    for cue in order:
        if len(asked) >= limit:
            break
        if len(models[cue]) != 1:
            continue
        pair = models[cue][0]
        seen = [(row["goal"], asked[i]) for i, row in groups[cue] if i in asked]
        choices = [
            (seen.count((row["goal"], v)), sum(g == row["goal"] for g, _ in seen), i)
            for i, row in groups[cue]
            if i not in asked
            if (v := pair[row["goal"]].predict(row)) is not None
        ]
        if choices:
            probe(cue, min(choices)[-1])
            if not models[cue]:
                contradicted = True

    selected = {}
    code = None if contradicted else shared_code()
    for cue, options in models.items():
        if not options or not any(i in asked for i, _ in groups[cue]):
            continue
        if code is not None and len(options) > 1:
            favored = [p for p in options if _signature(p) == code]
            if len(favored) == 1:
                options = favored
        for goal in (0, 1):
            routes = {p[goal] for p in options}
            if len(routes) != 1:
                continue
            route = routes.pop()
            # A nuisance channel can appear perfectly predictive on one
            # member of each repeated observation. Require the other members
            # of each repeated full scan to confirm a wider code.
            if route.binary_code() is None:
                repeated = defaultdict(list)
                for i, row in groups[cue]:
                    if row["goal"] == goal:
                        repeated[tuple(sorted(row["frame"].items()))].append(i)
                if any(
                    len(ids) > 1 and not all(i in asked for i in ids)
                    for ids in repeated.values()
                ):
                    continue
            selected[cue, goal] = route

    def read(cue, goal, take):
        route = selected.get((cue, goal))
        if route is None:
            return None
        return route.decode(take(route.action))

    return read
