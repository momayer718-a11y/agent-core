"""Retrospective information bound from identical public histories."""

from collections import Counter, defaultdict
from math import gcd


def context(trace, position, wire, informed):
    """State before hearing this request, indexed by the candidate being judged."""
    return (wire if informed else None, trace.order[:position], trace.closed[:position + 1],
            trace.outcomes[:position], trace.order[position])


def limits(world, entries):
    rows = []
    for informed in (False, True):
        # Only a context containing a first loss can add to first-loss coverage.
        firsts = Counter()
        for wire, trace in entries:
            for t, (prediction, actual) in enumerate(zip(trace.proposed, trace.outcomes)):
                if prediction != actual:
                    firsts[context(trace, t, wire, informed)] += 1
                    break
        healthy, jammed = Counter(), Counter()
        for wire, trace in entries:
            for t, (prediction, actual) in enumerate(zip(trace.proposed, trace.outcomes)):
                if prediction == actual:
                    key = context(trace, t, wire, informed)
                    if key in firsts:
                        counter = jammed if trace.mode == "stuck" else healthy
                        counter[key] += 1
        for widened in (False, True):
            totals = defaultdict(Counter)
            for key, hits in firsts.items():
                price = healthy[key] + (jammed[key] if widened else 0)
                divisor = gcd(price, hits)
                rate = price // divisor, hits // divisor
                totals[rate].update(groups=1, gains=hits, errors=price)
            for (cost, gain), total in sorted(totals.items()):
                rows.append([world, "with_stuck" if widened else "working",
                             "known" if informed else "unknown", cost, gain,
                             total["groups"], total["gains"], total["errors"]])
    return rows
