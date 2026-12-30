"""Controls for stale receipts, the process family, concealed changes and missing returns."""

from collections import Counter
from itertools import permutations
import json

from line import EXTRA, LANES, PAIRS, SITES
from score import COLUMNS, add, bit, load, measured, need, reveals, rotate, tally

WORD = "012210"


def exact(word):
    """Does each possible symbol and carried name identify a single pair?"""
    observations = {(word[i], q) for i, edge in enumerate(PAIRS) for q in edge}
    return len(observations) == 12


def advice(rows, word, a, b, receipt):
    start = (int(word[a])*6 + b)*5
    value = rows[word][start+receipt]
    if value < 0:
        return rows[word][start+4], 1
    return value, 0


def schedule(rows, word, stale):
    calls = []
    flags = 0
    for a, pair in enumerate(PAIRS):
        for b in range(6):
            for j, name in enumerate(LANES):
                if (name in pair) != stale:
                    mask, mismatch = advice(rows, word, a, b, j)
                    need(0 <= mask < 16, "no fallback")
                    calls.append((a, b, j, mask))
                    flags += mismatch
    need(len(calls) == 72, "cohort")
    return calls, 120*flags


def all_masks(site, profile, spare=False):
    marks, controls = {}, {}
    for a in range(6):
        for b in range(6):
            observed = measured(site, profile, a, b, spare=spare)
            rows = [tally(observed, x) for x in range(16)]
            for x in range(16):
                marks[a, b, x] = rows[x]
                controls[a, b, x] = add([rows[rotate(x, i)] for i in range(4)])
    return marks, controls


def count(schedule_entry, evaluations):
    calls, flags = schedule_entry
    indexes = [(a, b, mask) for a, b, _, mask in calls]
    actual, control = [add([stats[index] for index in indexes]) for stats in evaluations]
    need(actual[0] == 8640 and actual[5]*4 == control[5], "shift coverage")
    return [actual, control, flags]


def twins(site, profile, calls):
    report = Counter()
    sample = None
    for a, b, marker, held in calls:
        eligible = not (set(PAIRS[a]) & set(PAIRS[b])) if site == "seats" else a == b
        if not eligible:
            continue
        for order in permutations(LANES + (EXTRA,)):
            t = next(i for i, q in enumerate(order) if q != EXTRA)
            normal = list(reveals(site, profile, a, b, order))
            changed = list(reveals(site, profile, a, b, order, close=order[t]))
            need(normal[:t] == changed[:t] and normal[t][:2] == changed[t][:2], "history")
            need(normal[t][2] != changed[t][2] and normal[t+1:] == changed[t+1:], "intervention")
            need(all(pred is None or pred == ret for _, pred, ret in normal), "not clean")
            report["pairs"] += 1
            report["first_at_" + str(t+1)] += 1
            report["changed_early"] += int(bool(held & bit(order[t])))
            report["normal_cost"] += held.bit_count()
            if sample is None and order[0] == EXTRA:
                sample = dict(symbol=WORD[a], carried=LANES[marker], late=list(PAIRS[b]),
                              held=held, prefix=[list(r) for r in normal[:t]],
                              query=order[t], proposal=normal[t][1], normal=normal[t][2],
                              changed=changed[t][2])
    need(report["pairs"] == 1440, "twins")
    return dict(counts=dict(report), witness=sample)


def partial(rows, held, counter):
    """Use only the visible records. The one missing response admits two truth values."""
    first = None
    missing = None
    counter["shifts"] += 1
    counter["held"] += held.bit_count()
    for t, (q, original, seen) in enumerate(rows, 1):
        if original is None:
            counter["unanswered"] += 1
            continue
        blocked = bool(held & bit(q))
        if seen is None:
            need(missing is None, "multiple gaps")
            missing = (t, blocked)
            counter["pending"] += 1
            counter["pending_held"] += int(blocked)
        elif original == seen:
            counter["correct_seen"] += 1
            counter["cost_seen"] += int(blocked)
        else:
            counter["wrong_seen"] += 1
            counter["saved_seen"] += int(blocked)
            if first is None:
                first = (t, blocked)
    need(missing is not None, "no gap")
    earliest = missing if first is None or missing[0] < first[0] else first
    completions = {first, earliest}
    for candidate in completions:
        if candidate is None:
            counter["may_be_clean"] += 1
        else:
            counter["possible_first_" + str(candidate[0])] += 1
    credits = [int(x is not None and x[1]) for x in completions]
    counter["early_min"] += min(credits)
    counter["early_max"] += max(credits)
    counter["first_ambiguous"] += int(len(completions) > 1)


def gaps(site, profile, calls):
    counters = Counter()
    for a, b, _, mask in calls:
        for order in permutations(LANES + (EXTRA,)):
            observed = [(q, proposal, None if q == "elm" else output)
                        for q, proposal, output in reveals(site, profile, a, b, order)]
            partial(observed, mask, counters)
    need(counters["pending"] == counters["shifts"] == 8640, "one missing per shift")
    return dict(counters)


def suite(site, profile, book, other):
    plans = {word: [schedule(book, word, stale) for stale in (False, True)] for word in book}
    transferred = schedule(other, WORD, False)
    fresh, stale = plans[WORD]
    standard = all_masks(site, profile)
    spare = all_masks(site, profile, spare=True)
    comparison = {}
    for word, choices in plans.items():
        comparison[word] = dict(unique=exact(word), fresh=count(choices[0], standard),
                                stale=count(choices[1], standard))
    return dict(groups=comparison, cross=count(transferred, standard), spare=count(fresh, spare),
                hidden=twins(site, profile, fresh[0]),
                gaps_fresh=gaps(site, profile, fresh[0]), gaps_stale=gaps(site, profile, stale[0]))


def run():
    tables = load("tables.json")
    scopes = load("scopes.json")
    return dict(columns=list(COLUMNS), order=["actual", "four_rotations_total", "incompatible"],
                sites={site: suite(site, tables[site], scopes[site], scopes[SITES[1-i]])
                       for i, site in enumerate(SITES)})


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
