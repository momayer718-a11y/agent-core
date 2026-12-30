"""Recount from sets of positions, exact equal-size subsets and prefix counts."""

from collections import Counter, defaultdict
from csv import DictReader
from functools import cache
from itertools import combinations
from math import gcd

from audit_traces import HERE, LABELS, all_traces, certify_archive, check, load


@cache
def uniform(n, quantity, errors):
    """Actually visit all equally large choices of withheld positions."""
    choices = list(map(frozenset, combinations(range(n), quantity)))
    first = min(errors) if errors else None
    hit = sum(first in s for s in choices)
    saved = sum(len(s & errors) for s in choices)
    cost = sum(len(s - errors) for s in choices)
    numerators = (n * hit, n * saved, n * cost)
    check(all(v % len(choices) == 0 for v in numerators), "unexpected denominator")
    return tuple(v // len(choices) for v in numerators)


@cache
def stopped(word, mask):
    return frozenset(t for t, (q, digit) in enumerate(zip(word, mask[1::2], strict=True))
                     if int(digit) & (1 << "abc".index(q)))


def recount(n):
    summary = defaultdict(Counter)
    labels = LABELS[n] if n < 8 else (*LABELS[n][:4], "known", "reply")
    scope = Counter()

    def score(world, mode, wire, spec, old, delivered, series):
        word, site, cut = spec
        check(len(old) == len(delivered) == n, "missing answer")
        wrong = frozenset(i for i in range(n) if old[i] != delivered[i])
        t = min(wrong, default=n)
        slot = str(1 << "abc".index(site))
        if wire:
            series = [*series[:4], series[4 if wire > 0 else 5], series[-1]]
        fixed = "".join(str(int(i // 2 >= cut)) for i in range(2 * n + 1))
        for name, flags in zip((*labels, "fixed_a"), (*series, fixed), strict=True):
            chosen = stopped(word, flags)
            if t == n:
                tag = "clean"
            elif t in chosen:
                closes = flags[:2*t + 1:2]
                lag = len(closes) - len(closes.rstrip(slot))
                tag = "lead_" + str(lag) if lag else "arrival"
            else:
                tag = "after" if flags[2*t+2] == slot else "missed"
            if mode in ("physical", "meter") and (
                (n == 6 and world == "wheel" and name == "diff") or
                (n == 7 and name == "support")
            ):
                check(flags == "0" * (2 * cut) + slot * (2 * (n - cut) + 1),
                      "wrong before-request work budget")
                scope[world, mode, name] += len(chosen) - len(stopped(word, fixed))
            summary[world, mode, name][tag, wrong, len(chosen), len(wrong & chosen)] += 1

    total, seals = all_traces(n, score)
    check(all(value == 0 for value in scope.values()), "aggregate coverage differs")
    score_file = {6: "scores.csv", 7: "seven_scores.csv", 8: "eight_scores.csv"}[n]
    with (HERE / score_file).open(encoding="utf-8") as f:
        rows = list(DictReader(f))
    for row in rows:
        key = tuple(row.pop(field) for field in ("world", "mode", "policy"))
        got = {field: int(value) for field, value in row.items()}
        want = Counter(uniform_den=n)
        for (tag, errors, held, saved), count in summary.pop(key).items():
            want[tag] += count
            want["runs"] += count
            want["first"] += count * bool(errors)
            want["early"] += count * tag.startswith("lead_")
            want["wrong"] += count * len(errors)
            want["held"] += count * held
            want["saved"] += count * saved
            want["held_clean"] += count * held * (not errors)
            first, rescued, false = uniform(n, held, errors)
            want["uniform_first_num"] += count * first
            want["uniform_saved_num"] += count * rescued
            want["uniform_cost_num"] += count * false
        want["right"] = n * want["runs"] - want["wrong"]
        want["left"] = want["wrong"] - want["saved"]
        want["cost"] = want["held"] - want["saved"]
        want["kept"] = want["right"] - want["cost"]
        check(len(got) == 21 + n and all(want[k] == v for k, v in got.items())
              and set(want).issubset(got), f"independent score differs for {key}")
    check(not summary, "unscored method")
    return total, seals, len(rows)


def twins(n):
    cuts = [2, 4] if n == 6 else [3]
    size = 3 ** (n + 1) * len(cuts)
    no_more_visits = sum(3 ** (s + 1) * 2 ** (n - s) for s in cuts)
    labels = ["pan", "wheel"]
    if n == 7:
        labels = [s + tail for s in labels for tail in ("_coded", "_plain")]
    expected = [[world, before, after, str(size), str(size), str(size - no_more_visits),
                 str(no_more_visits)] for world in labels
                for before, after in (("physical", "meter"), ("hidden", "quiet"))]
    check(load("paired.csv" if n == 6 else "seven_pairs.csv") == expected, "paired count")


def price_classes():
    """Count distinct classes of the intervening word, without replaying a trace."""
    counts = defaultdict(Counter)
    for world in ("pan", "wheel"):
        for d in range(6):
            tail = 3 ** (5 - d)
            # For one site, d letters of two alternative types can be empty,
            # all identical or contain both. An identical word rules out one wire.
            if d == 0:
                blind = [(1, 2)]
            else:
                blind = [(2, 1), (2**d - 2, 0)]
            # Given the wire, just one word avoids the resetter entirely.
            informed = [(1, 1), (2**d - 1, 0)]
            for condition, groups, routes in (("unknown", blind, 2), ("known", informed, 1)):
                for words, false in groups:
                    if not words:
                        continue
                    contexts = words * 3 * (2 // routes)
                    for label, extra in (("working", 0), ("with_stuck", routes)):
                        g = gcd(false + extra, routes)
                        key = (world, label, condition, (false + extra) // g, routes // g)
                        counts[key].update(contexts=contexts, first=contexts * routes * tail,
                                           risk=contexts * (false + extra) * tail)
    want = sorted([[*map(str, key), str(v["contexts"]), str(v["first"]), str(v["risk"])]
                   for key, v in counts.items()])
    check(sorted(load("limits.csv")) == want, "information bound differs")
    return len(want)


def audit():
    check(certify_archive() == 1536, "development size")
    for n in (6, 7):
        twins(n)
    summary = []
    for length in (6, 7, 8):
        item = recount(length)
        print("OK independent replay", length, item, flush=True)
        summary.append(item)
    check(summary == [(43740, 130, 40), (131220, 300, 120), (34992, 272, 56)],
          "unexpected audit scope")
    check(price_classes() == 20, "frontier size")


if __name__ == "__main__":
    audit()
