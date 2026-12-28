"""An untrusted worker can choose new cuts but cannot drop cross obligations.

The trusted host supplies a frozen batch, authorization and two domain rules.
No model calls, private records or external operations.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations
from math import comb
from random import Random

Span = tuple[int, int]  # half-open
Witness = tuple[int, int]


@dataclass(frozen=True)
class Manifest:
    # A real host would use an immutable snapshot ID and policy version.
    rows: tuple[tuple[int, int], ...]  # certified partition, hidden label
    allowed: Span
    tenant: str = "lab"
    principal: str = "pair-check"
    purpose: str = "audit"
    epoch: int = 1
    policy: str = "same-label-v1"


@dataclass(frozen=True)
class Goal:
    left: Span
    right: Span | None = None

    @property
    def sizes(self):
        a = self.left[1] - self.left[0]
        b = self.right[1] - self.right[0] if self.right else 0
        return a, b

    @property
    def rank(self):
        a, b = self.sizes
        return a * b if b else comb(a, 2)


@dataclass(frozen=True)
class Cut:
    side: int
    at: int
    first: int = 0


class Reject(Exception):
    """No legal proof can be completed on this attempt."""


def derive(g: Goal, choice: Cut):
    """Only the host derives child identities, authorization and composition."""
    if (
        type(choice) is not Cut
        or any(type(x) is not int for x in (choice.side, choice.at, choice.first))
        or choice.side not in (0, 1)
        or (choice.side and not g.right)
        or g.rank <= 1
    ):
        raise Reject("bad cut")
    lo, hi = g.right if choice.side else g.left
    k = choice.at
    if not lo < k < hi:
        raise Reject("no strict descent")
    l, r = (lo, k), (k, hi)
    if not g.right:
        children = (Goal(l), Goal(r), Goal(l, r))
    elif not choice.side:
        children = (Goal(l, g.right), Goal(r, g.right))
    else:
        children = (Goal(g.left, l), Goal(g.left, r))
    live = [v for v in children if v.rank]
    if not 0 <= choice.first < len(live):
        raise Reject("bad ordering")
    live.insert(0, live.pop(choice.first))
    return live


def bisect(g):
    a, b = g.sizes
    side = int(b > a)
    lo, hi = g.right if side else g.left
    return Cut(side, (lo + hi) // 2)


def peel(g):
    side = int(g.sizes[0] == 1)
    lo, _ = g.right if side else g.left
    return Cut(side, lo + 1)


def impossible(rows, g):
    """Assumption: identical labels imply identical trusted partition keys."""
    keys = {rows[i][0] for i in range(*g.left)}
    if g.right:
        return keys.isdisjoint(rows[j][0] for j in range(*g.right))
    return len(keys) == g.sizes[0]


class Agenda:
    """Owned by the host. Save pending goals and joins, never a worker stack."""

    def __init__(self, manifest, span, *, table=None, prune=True):
        lo, hi = span
        a, b = manifest.allowed
        if (
            type(lo) is not int
            or type(hi) is not int
            or not 0 <= a <= lo < hi <= b <= len(manifest.rows) <= 128
            or hi - lo < 2
        ):
            raise Reject("out of scope")
        self.manifest = manifest
        self.table = {} if table is None else table
        self.prune = prune
        self.pending = [(Goal(span), False)]
        self.witness = None

    @property
    def potential(self):
        return sum(2 * g.rank - 1 for g, join in self.pending if not join)

    def advance(
        self, current: Manifest, propose: Callable[[Goal], Cut] = bisect, *, limit=50000
    ):
        counts = Counter()
        if current != self.manifest:
            return {"result": "unknown", "reason": "stale"}
        rows = current.rows
        while self.pending:
            g, join = self.pending[-1]
            if join:
                # Every child is negative. Any witness would have stopped us.
                self.table[current, self.prune, g] = None
                self.pending.pop()
                continue
            if counts["visits"] >= limit:
                return {"result": "unknown", "reason": "budget", **counts}
            counts["visits"] += 1
            if g.rank == 1 and not g.right:
                lo, hi = g.left
                g = Goal((lo, lo + 1), (lo + 1, hi))
            key = current, self.prune, g
            answer = None
            if key in self.table:
                counts["hits"] += 1
                answer = self.table[key]
            elif self.prune and impossible(rows, g):
                counts["pruned_pairs"] += g.rank
            elif g.rank == 1:
                counts["probes"] += 1
                i, j = g.left[0], g.right[0]
                if rows[i][1] == rows[j][1]:
                    answer = (i, j)
            else:
                counts["cuts"] += 1
                try:
                    children = derive(g, propose(g))
                except Reject as exc:
                    return {"result": "unknown", "reason": str(exc), **counts}
                self.pending[-1] = (g, True)
                self.pending.extend((child, False) for child in reversed(children))
                continue
            self.table[key] = answer
            self.pending.pop()
            if answer is not None:
                # The witness belongs to all open ancestors, never to siblings.
                self.witness = answer
                for parent, join in self.pending:
                    if join:
                        self.table[current, self.prune, parent] = answer
                self.pending.clear()
        return {
            "result": "found" if self.witness else "absent",
            "witness": self.witness,
            **counts,
        }


def solve(manifest, span, propose=bisect, *, table=None, limit=50000, prune=True):
    try:
        agenda = Agenda(manifest, span, table=table, prune=prune)
    except Reject as exc:
        return {"result": "unknown", "reason": str(exc)}
    return agenda.advance(manifest, propose, limit=limit)


def interruptions(m):
    results = {}
    for mode in ("answers_only", "agenda", "switch"):
        agenda = Agenda(m, m.allowed)
        totals = Counter()
        table = {}
        for i in range(12):
            if mode == "answers_only":
                step = solve(m, m.allowed, peel, table=table, limit=50)
            else:
                before = agenda.potential
                choice = bisect if mode == "switch" and i else peel
                step = agenda.advance(m, choice, limit=50)
                if agenda.potential >= before:
                    raise AssertionError("no progress")
            for k in ("visits", "cuts", "probes"):
                totals[k] += step.get(k, 0)
            if step["result"] != "unknown":
                break
        results[mode] = dict(totals, rounds=i + 1, result=step["result"])
    return results


def baseline(rows, span, *, index=False, omit_cross=False):
    """Strong fixed plan or an unsafe local-only partition, with early witnesses."""
    groups = defaultdict(list)
    for i in range(*span):
        bucket = rows[i][0] if index else 0
        half = int(i >= sum(span) // 2) if omit_cross else 0
        groups[bucket, half].append(i)
    probes = 0
    for group in groups.values():
        for i, j in combinations(group, 2):
            probes += 1
            if rows[i][1] == rows[j][1]:
                return "found", probes
    return "absent", probes


def report():
    metrics = {}
    for n in (32, 64, 128):
        span = (0, n)
        for layout in ("grouped", "shuffled", "dense"):
            rows = [(0 if layout == "dense" else i // 4, i) for i in range(n)]
            if layout == "shuffled":
                Random(718).shuffle(rows)
            m = Manifest(tuple(rows), span)
            table = {}
            split = solve(m, span, table=table)
            indexed, probes = baseline(rows, span, index=True)
            truth, all_pairs = baseline(rows, span)
            again = solve(m, (0, n // 2), table=table)
            if (
                split["result"] != truth
                or indexed != truth
                or again["result"] != truth
                or split.get("probes", 0) != probes
            ):
                raise AssertionError("reference mismatch")
            metrics[f"{layout}_{n}"] = {
                "geometry_upper_bound": comb(n, 2) + comb(n + 2, 4),
                "all_pairs": all_pairs,
                "index_probes": probes,
                "dynamic": split,
                "repeat_half": again,
            }
    n = 32
    span = (0, n)
    totals = Counter()
    for i, j in combinations(range(n), 2):
        rows = tuple((0, i if k == j else k) for k in range(n))
        m = Manifest(rows, span)
        bad, _ = baseline(rows, span, omit_cross=True)
        result = solve(m, span)
        totals["cases"] += 1
        totals["local_only_missed"] += int(bad != "found")
        totals["checked_missed"] += int(result["witness"] != (i, j))
    metrics["single_duplicate"] = dict(totals)
    # One implicit assumption broken by a perfectly well-formed manifest.
    drift = Manifest(((0, 9), (1, 9)), (0, 2))
    metrics["bad_partition"] = {
        "pruned": solve(drift, (0, 2)),
        "exhaustive": solve(drift, (0, 2), prune=False),
    }
    uniform = Manifest(tuple((i // 4, i) for i in range(64)), (0, 64))
    metrics["interruptions"] = interruptions(uniform)
    metrics["ordering"] = {
        "bisect": solve(uniform, (0, 64), limit=250),
        "peel": solve(uniform, (0, 64), peel, limit=250),
        "peel_unlimited": solve(uniform, (0, 64), peel),
    }
    return metrics


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
