"""Exhaustive, synthetic next-action distinguishability. No user error model."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from functools import cache
from itertools import product

DOMAINS = ("catalog", "patch", "kits")


@dataclass(frozen=True)
class Case:
    domain: str
    result: str
    fresh: bool
    effect: str
    grant: str
    budget: bool
    owner: bool


def cases():
    return [
        Case(*v)
        for v in product(
            DOMAINS,
            ("pass", "missing", "fail"),
            (False, True),
            ("none", "unknown", "confirmed"),
            ("none", "expired", "current"),
            (False, True),
            (False, True),
        )
    ]


def expected(c):
    """Product policy for a historical handoff attempt, never permission to write."""
    if c.effect == "unknown":
        return "reconcile"
    if c.effect == "confirmed":
        return "inspect_receipt"
    if not c.owner:
        return "assign"
    if not c.fresh or c.result != "pass":
        if not c.budget:
            return "request_budget"
        if not c.fresh:
            return "recheck"
        return "repair" if c.result == "fail" else "collect"
    return "inspect_proposal" if c.grant == "current" else "request_grant"


def ask(c):
    """Query only facts that can change the current recommendation."""
    seen = {}

    def read(key):
        seen[key] = getattr(c, key)
        return seen[key]

    effect = read("effect")
    if effect == "none" and read("owner"):
        if read("fresh") and read("result") == "pass":
            read("grant")
        else:
            read("budget")
    return tuple(sorted(seen.items()))


def ambiguity(rows, view):
    groups = defaultdict(Counter)
    for c in rows:
        groups[(c.domain, view(c))][expected(c)] += 1
    ambiguous = [g for g in groups.values() if len(g) > 1]
    return {
        "groups": len(groups),
        "ambiguous_groups": len(ambiguous),
        "cases_needing_detail": sum(sum(g.values()) for g in ambiguous),
        "best_errors": sum(sum(g.values()) - max(g.values()) for g in ambiguous),
    }


def minimal_tree(rows):
    """Exhaustively choose the next field that minimizes total reads.

    A leaf may stop only when all still-possible states have the same action.
    This is an information lower bound for this exact finite policy.
    """
    fields = tuple(asdict(rows[0]))[1:]

    @cache
    def solve(ids, keys):
        if len({expected(rows[i]) for i in ids}) == 1:
            return (0, "")
        choices = []
        for key in keys:
            branches = defaultdict(list)
            for i in ids:
                branches[getattr(rows[i], key)].append(i)
            if len(branches) < 2:
                continue
            rest = tuple(k for k in keys if k != key)
            choices.append(
                (
                    len(ids) + sum(solve(tuple(b), rest)[0] for b in branches.values()),
                    key,
                )
            )
        return min(choices)

    return solve(tuple(range(len(rows))), fields)


def study():
    rows = cases()
    fields = tuple(asdict(rows[0]))[1:]
    views = {
        "checks": lambda c: c.result,
        "checks_and_effect": lambda c: (c.result, c.effect),
        "plus_scope": lambda c: (c.result, c.effect, c.fresh),
        "plus_owner": lambda c: (c.result, c.effect, c.fresh, c.owner),
        "all": lambda c: c,
        "conditional": ask,
    }
    res = {name: ambiguity(rows, fn) for name, fn in views.items()}
    drops = {}
    for key in fields:
        drops[key] = ambiguity(
            rows, lambda c, key=key: tuple(getattr(c, k) for k in fields if k != key)
        )["best_errors"]
    return {
        "optimal": minimal_tree(rows),
        "cases": len(rows),
        "actions": dict(Counter(map(expected, rows))),
        "views": res,
        "without_one": drops,
        "conditional_reads": dict(Counter(len(ask(c)) for c in rows)),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
