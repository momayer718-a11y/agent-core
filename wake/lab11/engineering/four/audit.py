"""Recount by sets, first-order statistics and unordered remaining work.

No dispatch, reader, simulator, scoring or search code is imported here.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, product
import json
from math import comb, factorial
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITES = ("bins", "queue")
SINGLE = ("A", "B")
SIMPLE = ("point", "public", "latest", "busy")
FULL = SIMPLE + ("folded", "checked", "fill")
SIZES = dict(other=1728, both=1728, either=1728, extra=6912, dock=13824,
             delay=13824, missing=13824, two_missing=20736)
EMPTY = frozenset()


def demand(value, why):
    if not value:
        raise AssertionError(why)


def read(name):
    return json.loads((BASE / name).read_bytes())


def compare(got, expected, where):
    """Count and compare all leaves, including zero counts and exact key sets."""
    if isinstance(expected, dict):
        demand(type(got) is dict and got.keys() == expected.keys(), (where, "keys"))
        return sum(compare(got[k], expected[k], where + "/" + k) for k in expected)
    if isinstance(expected, list):
        demand(type(got) is list and len(got) == len(expected), (where, "length"))
        return sum(compare(g, e, where + "/" + str(i))
                   for i, (g, e) in enumerate(zip(got, expected, strict=True)))
    demand(type(got) is type(expected) and got == expected, (where, got, expected))
    return 1


def sets(n):
    return tuple(map(frozenset, combinations(range(n), n//2)))


def old_and_capacity():
    old = {str(n): {site: dict(inner=[1, 2], outer=[3, 4], weights=[n//2],
                               table=["parcel"+str(i) for i in range(n)],
                               shifts=comb(n, n//2)) for site in SITES} for n in (3, 4)}
    leaves = compare(read("old.json"), old, "history")
    cards = read("cards.json")
    examples = {}
    for n in (3, 4):
        size = len(sets(n))
        adjacent = size*(size-2) if n == 4 else 0
        examples[str(n)] = dict(schedules=size, equal=size, all_different=size*(size-1),
                                folded_answered=adjacent, folded_skipped=size if n == 4 else 0)
    expected = {"examples": examples}
    limits = {}
    for category, leave in (("sync_allowed", 1), ("sync_excluded", 0)):
        expected[category] = {}
        limits[category] = []
        for m in range(1, 6):
            rows = cards[category][str(m)]["example"]
            # Permutation bound from disjoint events, with a matching witness.
            limit = comb(m-leave, (m-leave)//2)
            demand(len(rows) == len(set(rows)) == limit, "capacity")
            for row in rows:
                demand(len(row) == m and row.count("?") == leave and set(row) <= set("AB?"),
                       "alphabet")
                for other in rows:
                    if row != other:
                        demand(("A", "B") in zip(row, other), "direction missing")
            limits[category].append(limit)
            expected[category][str(m)] = dict(example=rows, max=limit,
                                                rows=(m if leave else 1)*2**(m-leave))
    return leaves + compare(cards, expected, "cards"), limits


def changes(mode, u):
    if mode in ("other", "both", "either"):
        return [(mode, EMPTY, None)]
    if mode in ("ordinary", "shifted"):
        return [("A" if mode == "ordinary" else "B", EMPTY, None)]
    if mode == "nominal":
        # Relabeling is a bijection on the full ordered population.
        return [(owner, EMPTY, None) for owner in SINGLE]*2
    if mode == "extra":
        return [(owner, EMPTY, name) for owner in SINGLE for name in SINGLE]
    return [(owner, frozenset(g), None) for owner in SINGLE
            for g in combinations(u, 2 if mode == "two_missing" else 1)]


def world(site, u, x, y, mode, owner, changed):
    # A two-slot queue fails on the late positions. Bins fail without
    # the extra first-visit unit. A miss at either required input blocks both.
    a, b = (x, y) if site == "queue" else (u-x, u-y)
    if owner == "both":
        return x | y, a | b, "AB"
    if owner == "either":
        return x & y, a & b, "-" if x == y else "AB"
    if owner == "other":
        return x, a, "-"
    z, bad = (x, a) if owner == "A" else (y, b)
    if mode == "dock":
        z = z | changed
    if mode == "shifted":
        z = (y - (y-x)) | (x-y)
        demand(z == x, "the same pickup timetable must be possible")
    return z, bad, owner


def infer(method, u, x, y, z, mode, changed, extra):
    # Compute the first possible decision directly. Only a delayed receipt
    # can open another decision time in these cohorts.
    n = len(u)
    holes = changed if mode in ("missing", "two_missing", "delay") else EMPTY
    w = min(x-y, default=None)
    skip = (None, None, EMPTY, EMPTY)
    step = 0
    if method == "public":
        choice = None
    elif method == "busy":
        choice = extra or "A"
    elif method == "latest":
        choice = "B" if n-1 in y-x else "A"
    else:
        if w is None:
            return skip
        if method == "fill" and holes:
            # Restore a whole missing block only when all its members
            # have the same value in every compatible completion.
            possible = [p for p in sets(n) if p-holes == z-holes]
            if len(possible) == 1:
                z, holes = possible[0], EMPTY
        if method in ("checked", "folded") and len(z) != n//2:
            return skip
        if w in holes or (holes and method in ("checked", "folded")):
            if mode != "delay":
                return skip
            step, holes = 2, EMPTY
        if method == "folded":
            if not x & y:
                return skip
            choice = "A" if z in (x, u-x) else "B"
        else:
            choice = "A" if w in z else "B"
    return choice, step, z-holes, u-z-holes


def first_counts(n, k):
    if not k:
        return {None: factorial(n)}
    # Choose the remaining k-1 bad slots after the first. Permute the
    # identities in the good and bad slots independently.
    return {6*(n+j)+1: comb(n-1-j, k-1)*factorial(k)*factorial(n-k)
            for j in range(n-k+1)}


def action_counts(n, p, picked, bad, rotate):
    # Any p-element suffix occurs exactly p! (n-p)! times. Its first bad
    # identity is uniform if the prefix was clean. Explicit rotations here
    # avoid the inclusion formula used by the original implementation.
    counts = Counter()
    ways, k = factorial(p)*factorial(n-p), len(bad)
    for suffix in combinations(range(n), p):
        left = set(suffix)
        for offset in range(12 if rotate else 1):
            held = {suffix[(j+offset) % p] for j in range(p) if suffix[j] in picked}
            miss = len(bad-held)
            harm = len(held-bad)
            counts["held"] += ways*len(held)
            counts["missed"] += ways*miss
            counts["cost"] += ways*harm
            counts["caught"] += ways*(k-miss)
            counts["retained"] += ways*(2*n-k-harm)
            counts["clean_cost"] += ways*harm if not k else 0
            counts["first_caught"] += ways*(k-miss)//k if k and bad <= left else 0
    return counts


action_counts = lru_cache(None)(action_counts)


def label(*parts):
    return "/".join("-" if x is None else str(x) for x in parts)


def add_report(dst, n, split, target, predicted, bad, times):
    choice, step, slow, fast = predicted
    at = 6*(n+step) if choice else None
    named = choice is not None
    ok = named and choice == target
    with_one = named and target in SINGLE
    dec = dst["decisions"]
    for t, mul in times.items():
        dst["trace"][label(*split, at, choice, target, t)] += mul
        early = named and t is not None and at < t
        if early and ok:
            dst["lead"][str(t-at)] += mul
        flags = dict(named=named, right=ok, wrong=named and not ok, unresolved=not named,
                     clean_named=named and t is None, early_right=early and ok,
                     early_wrong=early and not ok, late=named and t is not None and not early,
                     never_on_error_runs=not named and t is not None, equal_named=2*named,
                     equal_right=with_one, equal_early_right=early and with_one)
        for name, units in flags.items():
            dec[name] += mul*units
    remain = n - (step or 0)
    for key, scope in (("slow", slow), ("fast", fast), ("rotating_slow", slow)):
        dst[key].update(action_counts(n, remain, scope, bad, key == "rotating_slow"))


def count(site, n, mode):
    u = frozenset(range(n))
    methods = FULL if mode != "nominal" else SIMPLE + (("folded",) if n == 4 else ())
    rows = {m: {k: Counter() for k in ("trace", "decisions", "lead", "slow",
                                        "fast", "rotating_slow")} for m in methods}
    totals, first, truth, divergence = (Counter() for _ in range(4))
    mult = factorial(n)
    for x, y in product(sets(n), repeat=2):
        if mode in ("ordinary", "shifted") and len(x & y) != 1:
            continue
        dx = x ^ y
        split = (6*min(dx)+1, 6*min(dx)+3) if dx else (None, None)
        for owner, changed, extra in changes(mode, u):
            z, stressed, target = world(site, u, x, y, mode, owner, changed)
            predictions = {m: infer(m, u, x, y, z, mode, changed, extra) for m in methods}
            for bad in (EMPTY, stressed):
                times = first_counts(n, len(bad))
                demand(sum(times.values()) == mult, "permutation denominator")
                totals.update(dict(runs=mult, requests=2*n*mult, unanswered=0,
                                   clean=mult*int(not bad), wrong=mult*len(bad),
                                   joint_effect=mult*int(mode != "other")))
                first.update({label(t): v for t, v in times.items()})
                divergence[label(*split)] += mult
                truth[target] += mult
                for method in rows:
                    add_report(rows[method], n, split, target, predictions[method], bad, times)
    return dict(methods=rows, totals=totals, first=first, divergence=divergence, truth=truth)


def twin_counts():
    # Four choices for the shared late station, then 3 and 2 for the
    # two private ones. The first error differs if the earliest station
    # in the three-station union is private. Complementation preserves this.
    stressed = 4*3*2*factorial(4)
    return dict(pairs=2*stressed, clean_pair=stressed, opposite_effect=2*stressed,
                same_visible=2*stressed, different_T=stressed*2//3)


def first_window_bound(site):
    """Post hoc deduction from the design, independent of the observed log sample."""
    u = frozenset(range(4))
    parts = Counter()
    for x, y in product(sets(4), repeat=2):
        if len(x & y) != 1:
            continue
        a, b = (x, y) if site == "queue" else (u-x, u-y)
        # Every first station leaves three freely permutable requests.
        parts["both_at_25"] += len(a & b)*factorial(3)
        parts["only_one_at_25"] += len(a ^ b)*factorial(3)
        parts["neither_at_25"] += len(u-(a | b))*factorial(3)
    demand(sum(parts.values()) == twin_counts()["pairs"]-twin_counts()["clean_pair"],
           "stressed pairs")
    return parts


def check_journal(records):
    grouped = defaultdict(list)
    for event in records:
        key = (event["kind"], event["case"])
        grouped[key].append({k: v for k, v in event.items() if k not in ("kind", "case")})
    tags = ("ordinary", "shifted", "common", "late", "gap")
    demand(set(grouped) == set(product(SITES, tags)), "journal sections")
    x, y = frozenset((0, 1)), frozenset((0, 2))
    u = frozenset(range(4))
    leaves = 0
    for site, tag in grouped:
        mode = dict(common="other", late="delay", gap="missing").get(tag, tag)
        owner = "other" if tag == "common" else ("B" if tag in ("shifted", "gap") else "A")
        changed = frozenset([1]) if tag in ("late", "gap") else EMPTY
        z, bad, target = world(site, u, x, y, mode, owner, changed)
        tokens = dict(point=1, folded=1, latest="A", busy="A")
        inside = {}
        for lane, late in (("A", x), ("B", y)):
            inside[lane] = [[6*q, 6*q+1+(q in late), 6*q+2+(q in late),
                             1+(site == "bins")+(q in late)] for q in range(4)]
        expected = [dict(op="handoff", at=24, alternatives=tokens, inside=inside)]
        earliest = None
        for j, q in enumerate((1, 2, 3, 0, None)):
            now = 24+6*j
            seen = []
            for loc in range(4):
                at = 6*loc+3+(loc in z)
                available = at+1 if loc not in changed else (30 if tag == "late" else None)
                seen.append([6*loc, at, available] if available and available < now else None)
            for m in ("point", "folded", "checked", "fill", "latest", "busy", "public"):
                name, step, slow, fast = infer(m, u, x, y, z, mode, changed, None)
                if step is not None and j > step:
                    continue
                packet = tokens["point"] if m in ("checked", "fill") else tokens.get(m)
                expected.append(dict(op="decision", at=now, method=m, packet=packet, seen=seen,
                                     selected=name if step == j else None,
                                     slow=sum(2**i for i in slow) if step == j else 0,
                                     fast=sum(2**i for i in fast) if step == j else 0))
            if q is None:
                break
            old = "parcel"+str(q)
            expected.append(dict(op="request", at=now+1, q=q, old=old))
            if q in bad and earliest is None:
                earliest = now+1
            expected.append(dict(op="result", at=now+6, q=q,
                                 pickup=None if q in bad else now+4+(site == "queue"),
                                 answer="unfilled" if q in bad else old))
        expected.append(dict(op="score", joint=tag != "common", first=earliest,
                             target=target, split=[7, 9]))
        leaves += compare(grouped[site, tag], expected, site+"/"+tag)
    for site in SITES:
        prefixes = [[ev for ev in grouped[site, tag] if ev.get("at", 25) <= 24]
                    for tag in ("ordinary", "shifted", "common")]
        demand(prefixes[0] == prefixes[1] == prefixes[2], "same visible evidence")
    return leaves


def run():
    leaves, limits = old_and_capacity()
    records = [json.loads(s) for s in (BASE / "log.jsonl").read_bytes().splitlines()]
    leaves += check_journal(records)
    summary = {}
    for stage, n, runs in (("dev", 3, 432), ("main", 4, 6912)):
        expected = {k: count(k, n, "nominal") for k in SITES}
        demand(all(t["totals"]["runs"] == runs for t in expected.values()), "base counts")
        leaves += compare(read(stage+".json"), expected, stage)
        summary[stage] = runs
    expected = {}
    for site in SITES:
        groups = {mode: count(site, 4, mode) for mode in SIZES}
        for mode, runs in SIZES.items():
            demand(groups[mode]["totals"]["runs"] == runs, mode)
        twins = {tag: count(site, 4, tag)["methods"] for tag in ("ordinary", "shifted")}
        groups["twins"] = dict(counts=twin_counts(), scores=twins)
        expected[site] = groups
    leaves += compare(read("controls.json"), expected, "controls")
    summary.update(SIZES)
    return dict(sites=list(SITES), unpaired_per_site=summary, pairs_per_site=twin_counts(),
                matched_values=leaves, journal_events=len(records), capacities=limits,
                derived_stressed_pairs={site: first_window_bound(site) for site in SITES})


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
