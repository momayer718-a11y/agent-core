"""Offline finite experiment. One subject, revision and authorization scope.

A source identifies one immutable, independently checked observation. A failed
test is a usable observation. A malformed reply is still billed but supplies
none. The auditor never gets to query a missing source.
"""

import json
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import combinations, product
from math import comb

from .matrix import compare

ROUTE = "route"


@dataclass(frozen=True)
class Receipt:
    attempt: str
    units: int
    observation: tuple[str, int | None] | None


def shares(items, value):
    """Exact Shapley, leave-one-out, and arrival credit over a tiny trace."""
    n = len(items)
    if n > 12:
        raise ValueError("exact attribution restricted to small audits")
    values = [
        value(dict(items[i] for i in range(n) if mask & (1 << i)))
        for mask in range(1 << n)
    ]
    out = []
    for i in range(n):
        bit = 1 << i
        credit = sum(
            Fraction(values[m | bit] - v, n * comb(n - 1, m.bit_count()))
            for m, v in enumerate(values)
            if not m & bit
        )
        out.append(
            {
                "shapley": credit,
                "leave_out": values[-1] - values[-1 - bit],
                "arrival": values[2 * bit - 1] - values[bit - 1],
            }
        )
    return out


def audit(receipts, value):
    attempts, facts = {}, {}
    for r in receipts:
        if not r.attempt or type(r.units) is not int or r.units < 0:
            raise ValueError("invalid settlement")
        if attempts.setdefault(r.attempt, r) != r:
            raise ValueError("inconsistent replay")
        if r.observation is not None:
            source, reading = r.observation
            if not source or (reading is not None and type(reading) is not int):
                raise ValueError("invalid observation")
            if facts.setdefault(source, reading) != reading:
                raise ValueError("inconsistent source")
    credit = shares(tuple(facts.items()), value)
    return {
        "units": sum(r.units for r in attempts.values()),
        "attempts": len(attempts),
        "sources": dict(zip(facts, credit, strict=True)),
    }


def verdict(readings):
    """A test is meaningful only in a matching specification + test pair."""
    findings = {
        "counterexample" if v != readings["test" + k[4:]] else "verified"
        for k, v in readings.items()
        if k.startswith("spec")
        and v in (0, 1)
        and readings.get("test" + k[4:]) in (0, 1)
    }
    return next(iter(findings)) if len(findings) == 1 else "unknown"


def resolved(readings):
    return int(verdict(readings) != "unknown")


def worlds(n, portable):
    """Uniform route, specification bits and defect. Inapplicable tests abstain."""
    rows = []
    for route, bits, defect in product(range(n), product((0, 1), repeat=n), (0, 1)):
        row = {ROUTE: route}
        for i, v in enumerate(bits):
            row[f"spec{i}"] = v
            row[f"test{i}"] = v ^ defect if portable or i == route else None
        rows.append((row, "counterexample" if defect else "verified"))
    return rows


def optimum(rows, budget, *, routing=True, adaptive=True):
    """Max covered worlds. Policy sees previously purchased readings only."""
    if type(budget) is not int or budget < 0:
        raise ValueError("invalid budget")
    allowed = tuple(k for k in rows[0][0] if routing or k != ROUTE)

    @cache
    def solve(indices, observed, remaining):
        if resolved(dict(observed)):
            return len(indices)
        available = set(allowed).difference(dict(observed))
        if not remaining or not available:
            return 0
        best = 0
        for key in sorted(available):
            groups = {}
            for i in indices:
                groups.setdefault(rows[i][0][key], []).append(i)
            best = max(
                best,
                sum(
                    solve(
                        tuple(group),
                        tuple(sorted((*observed, (key, bit)))),
                        remaining - 1,
                    )
                    for bit, group in groups.items()
                ),
            )
            if best == len(indices):
                break
        return best

    if adaptive:
        return solve(tuple(range(len(rows))), (), budget)
    # The fixture never produces conflicting certificates, so padding a fixed
    # set cannot invalidate an existing verdict.
    return max(
        sum(resolved({k: row[k] for k in keys}) for row, _ in rows)
        for keys in combinations(allowed, min(len(allowed), budget))
    )


def routed(row):
    route = row[ROUTE]
    return tuple(
        Receipt(str(i), 1, (k, row[k]))
        for i, k in enumerate((ROUTE, f"spec{route}", f"test{route}"))
    )


def twins(n=4):
    logs, report = [], {}
    for portable in (False, True):
        rows = worlds(n, portable)
        traces = [routed(row) for row, _ in rows]
        logs.append(traces)
        failed = 0
        zero = 0
        for trace, (_, label) in zip(traces, rows, strict=True):
            if verdict(dict(r.observation for r in trace)) != label:
                raise AssertionError("incorrect verdict")
            failed += int(label == "counterexample")
            zero += int(audit(trace, resolved)["sources"][ROUTE]["shapley"] == 0)
        report["portable" if portable else "single"] = {
            "worlds": len(rows),
            "routed_counterexamples": failed,
            "routed_zero_route_credit": zero,
            "best_fixed": optimum(rows, 3, adaptive=False),
            "best_adaptive": optimum(rows, 3),
            "no_route": {b: optimum(rows, b, routing=False) for b in (2, 3, 4, 5)},
        }
    report["identical_logs"] = logs[0] == logs[1]
    return report


def copies(count, either):
    # Same source repeated in distinct paid attempts. A second source is
    # substitutable in one game and complementary in the other.
    items = [("a", 1)] * count + [("b", 1)]

    def value(d):
        return int(bool(d) if either else len(d) == 2)

    raw = shares(items, value)
    receipts = [Receipt(str(i), 1, obs) for i, obs in enumerate(items)]
    grouped = audit(receipts, value)
    return {
        "units": grouped["units"],
        "a_raw": sum(r["shapley"] for r in raw[:-1]),
        "a_grouped": grouped["sources"]["a"]["shapley"],
        "sum_leave_out_raw": sum(r["leave_out"] for r in raw),
    }


def study():
    trace = routed(worlds(4, False)[1][0])
    invalid = Receipt("invalid", 1, None)
    return {
        "off_route": compare(),
        "failed_test": audit((*trace, invalid, invalid), resolved),
        "twins": twins(),
        "copies": {
            name: {n: copies(n, either) for n in (1, 3, 9)}
            for either, name in ((True, "alternatives"), (False, "pair"))
        },
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, default=str, sort_keys=True))
