"""Learn when it might pay to rehearse a future question.

Permitted only for deterministic reviewed computations over a stable snapshot.
A guess lives only inside a tentative replay. It never enters a receipt.
"""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations

from .trial import indices, queries


def features(n, q, history):
    """Observable properties, independent of the speaker, answer key and case."""
    facts = set()
    width = q.bit_count()
    for a, b in ((1, 4), (1, 2), (3, 4), (7, 8)):
        facts.add(("above-" if b * width > a * n else "at-most-") + f"{a}/{b}")
    if history:
        prev, answer = history[-1]
        facts.add("after-conflict" if answer else "after-clear")
        facts.add(
            "same"
            if width == prev.bit_count()
            else ("smaller" if width < prev.bit_count() else "larger")
        )
        for d in (1, 2, 4, 8):
            facts.add(
                ("within-" if (q ^ prev).bit_count() <= d else "beyond-") + str(d)
            )
        if len(history) > 1:
            facts.add("same-last-two" if history[-2][1] == answer else "flipped")
    return facts


@dataclass(frozen=True)
class Rule:
    """Predict a safe set when all predicates hold. None means wait."""

    conditions: tuple | None

    def predicts_safe(self, n, q, history):
        if self.conditions is None:
            return False
        if not self.conditions:
            return True
        have = features(n, q, history)
        return all(x in have for x in self.conditions)


def learn(rows, penalty=15):
    """Synthesize a short condition. Training traces must be independently verified."""
    support = Counter()
    mistakes = Counter()
    for n, trace in rows:
        history = []
        for q, y in trace:
            facts = sorted(features(n, q, history))
            for k in range(3):
                for clause in combinations(facts, k):
                    support[clause] += 1
                    mistakes[clause] += int(y)
            history.append((q, y))

    def score(key):
        return support[key] - (1 + penalty) * mistakes[key]

    best = min(support, key=lambda k: (-score(k), len(k), k)) if support else None
    if best is None or score(best) <= 0:
        return Rule(None), {"candidates": len(support), "support": 0, "mistakes": 0}
    return Rule(best), {
        "candidates": len(support),
        "support": support[best],
        "mistakes": mistakes[best],
    }


class Restart(Exception):
    """A prediction failed. Drop the speculative call stack and run again."""


def compile_method(solve, rule, stats, *, width=32, advance_allowed=False):
    """A reusable transformation of a one-question-at-a-time procedure.

    The application controls advance_allowed. The head of every real batch
    must be requested by the original solver using only confirmed evidence.
    """
    if not 1 <= width <= 32:
        raise ValueError("out of range")

    def invoke(items, ask):
        index = indices(items)
        cache = {}
        waiting = {}
        stats.clear()
        stats.update(passes=0, logical=0, guessed=0, wrong=0, extra=0, sent=0)
        path = []

        def flush():
            if not waiting:
                return
            qs = list(waiting)
            actual = tuple(ask([waiting[q][0] for q in qs]))
            if len(actual) != len(qs) or any(type(y) is not bool for y in actual):
                raise ValueError("invalid receipt")
            mismatch = 0
            for q, y in zip(qs, actual, strict=True):
                if waiting[q][1] and y:
                    mismatch += 1
                cache[q] = y
            stats["sent"] += len(qs)
            stats["wrong"] += mismatch
            waiting.clear()
            if mismatch:
                raise Restart

        def query(batch):
            original = tuple(batch)
            masks = queries(original, index)
            if len(masks) != 1:
                raise ValueError("expected one logical question")
            q = masks[0]
            stats["logical"] += 1
            if q not in cache and q not in waiting:
                predict = (
                    advance_allowed
                    and len(waiting) + 1 < width
                    and rule.predicts_safe(len(items), q, path)
                )
                waiting[q] = tuple(original[0]), predict
                stats["guessed"] += int(predict)
                if not predict:
                    flush()
            y = cache.get(q, False)
            path.append((q, y))
            return (y,)

        while True:
            path.clear()
            stats["passes"] += 1
            try:
                reply = solve(items, query)
                flush()
            except Restart:
                continue
            if any(cache[q] != y for q, y in path):
                raise AssertionError("a hypothesis escaped")
            stats["extra"] = len(cache.keys() - {q for q, _ in path})
            return reply

    return invoke
