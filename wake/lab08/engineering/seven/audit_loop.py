"""Verify recurrence, paired damage, opposite histories and replacement."""

from collections import Counter, defaultdict
from itertools import product

from audit_cart import coincide, construct
from audit_scope import EVERY, MODES, NAMES, at, choose, decode, evidence, outcome, replay, viable
from audit_transfer import verify_choice, wiring
from crosscheck import audit, check, same, table


def schedules(held):
    n = 5 if held else 4
    series = ((2, 3, 6, 11), (2, 8, 9, 11)) if held else ((2, 4, 6, 12), (2, 8, 10, 12))
    order = "2013" if held else "0123"
    lanes = [tuple(4 * s[int(k)] + 3 if held else s[int(k)] for k in order) for s in series]
    words = [format(v, "0" + str(n) + "b") for v in range(2**n)]
    for wire, first, lag, dock, text in product(wiring(), (0, 1), range(1, n), (0, 1), words):
        xs = [(10,) * 4] * 12 + [lanes[int(bit)] for bit in text * 6]
        meta = dict(wire=wire, first=first, prefix=len(xs) - 17, lag=lag, dock=dock,
                    tempo=text, order=order)
        yield meta, construct(xs, wire, lag, dock, 227 if held else 157)


def mark_check(i, q, a, goals, marks, cells):
    first = next((j for j in range(12, len(q)) if q[j][1] < goals[j]), None)
    fork = next((j for j, (s, t) in enumerate(zip(q, a, strict=True)) if s != t), None)
    covered = identical = None
    ordinary = set()
    additional = {}
    excluded = set()
    for j in range(4, len(q)):
        query = at(q, j)
        check(at(a, j) == query, "changed raw inputs")
        if j == fork or j >= len(q) - 5:
            joint = frozenset(ordinary)
            left = joint.union((x, ok) for _, x, ok in excluded)
            right = joint.union(additional.values())
            raw = choose(left, query)[1]
            after = choose(right, query)[1]
            full = right if first is None or first >= j else right.union([(at(q, first), False)])
            one = choose(full, query)[1]
            check((raw, one) == (q[j][1], a[j][1]), "cell reconstruction")
            if j == fork:
                check(first is not None and j > first and raw == after, "same origin")
            if j >= len(q) - 5:
                base = choose(joint, query)[1]
                mixed = choose(left | right, query)[1]
                ready = covered is not None
                if ready:
                    check(after == one, "covered mark")
                usable = (ready and fork is not None and fork < j and raw != one
                          and raw == base and one == mixed == after)
                witnesses = [p for p, entry in additional.items()
                             if usable and choose(left.union([entry]), query)[1] != raw]
                bits = sum(2**k for k in witnesses)
                same(next(cells), dict(id=i, pos=j + 5 - len(q), quiet=raw, once=one,
                                       target=goals[j], covered=int(ready), common=base,
                                       with_a=after, with_b=raw, both=mixed, group=int(usable),
                                       switches=format(bits, "x")), "later waits")

        if q[j][1] and a[j][1]:
            check(q[j] == a[j], "mismatched receipts")
            ordinary.add((query, a[j][2] == 2))
        elif a[j][1]:
            additional[j] = query, a[j][2] == 2
        elif q[j][1]:
            excluded.add((j, query, q[j][2] == 2))
        if first is not None and j > first and a[j][1] and a[j][2] > 2:
            if identical is None and query == at(q, first):
                identical = j
            already = ordinary.union(additional.values())
            if covered is None and evidence(at(q, first), already)[1] == EVERY:
                covered = j
    def blank(x):
        return "" if x is None else x
    same(next(marks), dict(id=i, first=blank(first), fork=blank(fork), covered=blank(covered),
                           identical=blank(identical), added=len(additional), skipped=len(excluded)),
         "first intervention")


def review(data, held=False):
    tag = "repeat" if held else "loop"
    repairs, marks, cells, opponents = (iter(table(data, tag, name))
                                       for name in ("repair", "marks", "cells", "opponents"))
    totals = defaultdict(Counter)
    queries = []
    good = defaultdict(list)
    series = {}
    state = {}

    def validate(i, meta, name, actual, goals, edits):
        series[name] = actual
        if name in MODES:
            state[name] = replay(i, meta, name, actual, goals, edits)
        else:
            verify_choice(i, meta, name, actual, goals, edits)
        if name != "oracle":
            return
        quiet = series["quiet"]
        mark_check(i, quiet, series["once"], goals, marks, cells)
        for j in range(12, len(quiet)):
            if quiet[j][1] == 0:
                key = (quiet[:j], quiet[j][0])
                if goals[j]:
                    queries.append((i, j, key))
                    break
                good[key].append(i)

        for mode in MODES:
            levels, proven = state[mode]
            fact, k, mistakes = outcome(meta, mode, series, goals, levels, proven)
            width = len(meta["tempo"])
            packed = "".join(map(lambda v: format(v, "x"), levels))
            depth = "/".join(packed[j:j + width] for j in range(0, len(packed), width))
            row = next(repairs)
            same(row, dict(id=i, rule=mode, first="" if k is None else k,
                           own=mistakes[0] if mistakes else "", last=mistakes[-1] if mistakes else "",
                           depth=depth, **{a: b for a, b in fact.items() if a != "cases"}), "repeat")
            targets = "".join(map(str, goals[-5:]))
            for kind, value in (("all", "*"), ("lag", meta["lag"]), ("dock", meta["dock"]),
                                ("target", targets)):
                totals[mode, kind, str(value)].update(fact)
    report = audit(data, tag, schedules(held), NAMES, validate)
    for i, j, key in queries:
        options = good[key]
        same(next(opponents), dict(id=i, first=j, count=len(options),
                                   same_good=min(options) if options else ""), "first opponent")
    check(all(next(g, None) is None for g in (opponents, marks, cells, repairs)), "extra audit rows")
    for r in table(data, tag, "totals"):
        key = r["rule"], r["dimension"], r["value"]
        same(r, totals.pop(key), "repair results")
    check(not totals, "missing repair table")
    for fn in (decode, viable, coincide):
        fn.cache_clear()
    return report
