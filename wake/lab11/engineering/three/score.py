"""Evaluate fixed advice against a shadow table, keeping the first wrong request."""

from collections import Counter
from itertools import permutations
import json
from pathlib import Path

from line import LANES, EXTRA, PAIRS, SITES, Shift
from policy import lookup

ROOT = Path(__file__).resolve().parent
COLUMNS = ("shifts", "requests", "unanswered", "correct", "wrong", "held",
           "saved", "cost", "retained", "remaining", "clean", "clean_cost",
           "early", "at_request", "after", "lead1", "lead2", "lead3", "lead4", "lead5")


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def load(name):
    return json.loads((ROOT / name).read_bytes())


def bit(q):
    return 1 << LANES.index(q)


def rotate(mask, steps):
    return ((mask << steps) | (mask >> (4 - steps))) & 15


def add(rows):
    return [sum(vals) for vals in zip(*rows, strict=True)]


def named(row):
    return dict(zip(COLUMNS, row, strict=True))


def reveals(site, profile, a, b, order, spare=False, close=None):
    plant = Shift(site, PAIRS[a], PAIRS[b], spare)
    for q in order:
        original = profile["table"].get(q)
        result = plant.work(q, close=(q == close))
        yield q, original, result


def measured(site, profile, a, b, spare=False, close=None):
    """Run every order before identifying T. No receiver can read these results."""
    hist = Counter()
    masks = Counter()
    orders = 0
    for order in permutations(LANES + (EXTRA,)):
        trace = list(reveals(site, profile, a, b, order, spare, close))
        failures = [(pos, bit(q)) for pos, (q, proposal, actual) in enumerate(trace, 1)
                    if proposal is not None and proposal != actual]
        need(sum(p is None for _, p, _ in trace) == 1, "old unanswered")
        masks[sum(value for _, value in failures)] += 1
        if failures:
            hist[failures[0]] += 1
        orders += 1
    need(orders == 120 and len(masks) == 1, "orders differ in more than timing")
    return next(iter(masks)), hist


def tally(observed, mask):
    """Each fixed mask is already recorded before the first request."""
    wrong, hist = observed
    n = 120
    errors = n * wrong.bit_count()
    correct = 4*n - errors
    held = n * mask.bit_count()
    saved = n * (mask & wrong).bit_count()
    cost = held - saved
    leads = [0]*5
    for (pos, value), size in hist.items():
        if value & mask:
            leads[pos-1] += size
    early = sum(leads)
    return [n, n*5, n, correct, errors, held, saved, cost, correct-cost, errors-saved,
            n if not wrong else 0, cost if not wrong else 0,
            early, 0, sum(hist.values())-early, *leads]


def advice(book, code, context):
    if code == "all":
        return 15
    if code == "keep":
        return 0
    mask = lookup(book, code, *context)
    need(0 <= mask <= 15, "missing in-domain record")
    return mask


def summarize(site, profile, book, joint):
    # First bind every receiver's frozen output, while the next request and
    # all returned values are still absent. The grouping only saves replays.
    contexts = [(i, j, k) for i, pair in enumerate(PAIRS) for j in range(6)
                for k in ([LANES.index(x) for x in pair] if joint else [None])]
    choices = {code: [advice(book, code, c) for c in contexts] for code in [*book, "all", "keep"]}
    trials = {(a, b): measured(site, profile, a, b) for a in range(6) for b in range(6)}
    fixed, controls = {}, {}
    for a, b in trials:
        for mask in range(16):
            fixed[a, b, mask] = tally(trials[a, b], mask)
        for mask in range(16):
            controls[a, b, mask] = add([fixed[a, b, rotate(mask, r)] for r in range(4)])

    scores = {}
    for code, masks in choices.items():
        pointers = [(a, b, m) for (a, b, _), m in zip(contexts, masks, strict=True)]
        row = add([fixed[t] for t in pointers])
        control = add([controls[t] for t in pointers])
        need(row[5]*4 == control[5], "coverage mismatch")
        scores[code] = [row, control]

    optimum = {}
    for width in ([2, 3] if joint else [2]):
        entries = {word: named(v[0]) for word, v in scores.items()
                   if len(word) == 6 and set(word) <= set("012"[:width])}
        need(len(entries) == width**6, "code count")
        costs = Counter(d["cost"] for d in entries.values() if d["remaining"] == 0)
        optimum[str(width)] = dict(
            exact=sum(costs.values()), costs={str(k): n for k, n in costs.items()},
            best=sorted(w for w, d in entries.items() if not d["remaining"] and d["cost"] == min(costs)),
        )
    return dict(scores=scores, optimum=optimum)


def run(joint):
    profiles = load("tables.json")
    frozen = load("joint.json" if joint else "early.json")
    return dict(columns=list(COLUMNS), pair_order=["actual", "four_rotations_total"],
                sites={site: summarize(site, profiles[site], frozen[site], joint) for site in SITES})
