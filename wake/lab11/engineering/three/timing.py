"""Causal replay with an isolated observer, a decision log and equal-size controls."""

from collections import Counter
from itertools import permutations
import json
import subprocess
import sys

from line import EXTRA, LANES, PAIRS, SITES, Shift
from score import COLUMNS, ROOT, add, bit, load, need

WORD = "012210"
PHASES = ["handoff"] + [name + str(t) for t in range(1, 6) for name in ("ask", "done")] + ["absent"]
DEMO = ("new", "yew", "oak", "elm", "fir")


class Reader:
    def __init__(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", str(ROOT / "observer.py")],
            text=True, encoding="ascii", stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def consult(self, site, live, packets):
        self.proc.stdin.write(json.dumps([site, live, packets]) + "\n")
        self.proc.stdin.flush()
        result = tuple(json.loads(self.proc.stdout.readline()))
        need(len(result) == len(packets) and all(0 <= value <= 15 and (value & ~live) == 0
                                                 for value in result), "decisions")
        return result

    def close(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        need(self.proc.wait(timeout=90) == 0, "reader failed")


def names(mask):
    return [q for q in LANES if bit(q) & mask]


def trace(reader, site, profile, order):
    """Observers in different timing arms share outcomes, never future requests."""
    starts = [(i, j, LANES.index(q)) for i, pair in enumerate(PAIRS) for j in range(6)
              for q in pair]
    packets = [(WORD[i], j, k) for i, j, k in starts]
    plants = [Shift(site, PAIRS[i], PAIRS[j]) for i, j, _ in starts]
    demo = starts.index((0, 1, 0))
    log = []
    stamp = []
    results = []
    live = 15

    def note(tick, kind, **values):
        if order == DEMO:
            log.append(dict(site=site, tick=tick, event=kind, **values))

    def stamp_now(tick, phase):
        # One response per independent shift in this arm. A phase with a
        # later receipt contributes no advice until it actually receives it.
        need(phase == len(stamp), "clock")
        response = reader.consult(site, live, packets)
        stamp.append((phase, live, response))
        note(tick, "record", arm=PHASES[phase], visible=LANES[packets[demo][2]],
             live=names(live), held=names(response[demo]))

    note(0, "open", symbol=packets[demo][0], later=list(PAIRS[packets[demo][1]]))
    stamp_now(0, 0)
    for tick, query in enumerate(order, 1):
        old = profile["table"].get(query)
        note(tick, "request", query=query, proposal=old)
        stamp_now(tick, 2*tick-1)
        observed = tuple(plant.work(query) for plant in plants)
        results.append((query, old, observed))
        note(tick, "reveal", query=query, outcome=observed[demo])
        if query != EXTRA:
            live ^= bit(query)
        stamp_now(tick, 2*tick)
    need(live == 0 and len(stamp) == 11, "end of work")
    stamp.append((11, 0, (0,)*len(starts)))
    return stamp, results, log


def rotations(mask, live):
    basis = [1 << k for k in range(4) if live & (1 << k)]
    if not basis:
        return [0]*12
    selected = [i for i, b in enumerate(basis) if b & mask]
    return [sum(basis[(i+r) % len(basis)] for i in selected) for r in range(12)]


def one(wrong, t, first, phase, held):
    errors = wrong.bit_count()
    saved = (held & wrong).bit_count()
    size = held.bit_count()
    cost = size - saved
    leads = [0]*5
    on_request = 0
    if first & held:
        delay = t - (phase+1)//2
        if delay > 0:
            leads[delay-1] = 1
        else:
            need(phase == 2*t-1, "retroactive hold")
            on_request = 1
    early = sum(leads)
    return [1, 5, 1, 4-errors, errors, size, saved, cost, 4-errors-cost, errors-saved,
            int(not errors), 0 if errors else cost, early, on_request,
            int(bool(errors))-early-on_request, *leads]


def evaluate(reader, site, profile):
    groups = Counter()
    example = []
    for order in permutations(LANES + (EXTRA,)):
        stamped, results, log = trace(reader, site, profile, order)
        example.extend(log)
        for j in range(72):
            bad = [(t, bit(q)) for t, (q, p, outcomes) in enumerate(results, 1)
                   if p is not None and outcomes[j] != p]
            t, first = bad[0] if bad else (0, 0)
            wrong = sum(v for _, v in bad)
            for phase, live, replies in stamped:
                groups[phase, live, replies[j], wrong, t, first] += 1
    totals = {name: [[0]*len(COLUMNS), [0]*len(COLUMNS)] for name in PHASES}
    for (phase, live, mask, wrong, t, first), count in groups.items():
        shifts = rotations(mask, live)
        need(all(value.bit_count() == mask.bit_count() for value in shifts), "unequal coverage")
        actual = one(wrong, t, first, phase, mask)
        control = add([one(wrong, t, first, phase, value) for value in shifts])
        target = totals[PHASES[phase]]
        for bucket, row in enumerate((actual, control)):
            for i, value in enumerate(row):
                target[bucket][i] += value * count
    need(all(x[0] == 8640 and y[0] == 12*8640 and x[5]*12 == y[5]
             for x, y in totals.values()), "clock denominator")
    return totals, example


def run():
    profiles = load("tables.json")
    reader = Reader()
    details, journal = {}, []
    try:
        for site in SITES:
            details[site], log = evaluate(reader, site, profiles[site])
            journal.extend(log)
    finally:
        reader.close()
    return dict(columns=list(COLUMNS), pair_order=["actual", "twelve_rotations_total"],
                sites=details), journal


def log_bytes(journal):
    return "".join(json.dumps(x, sort_keys=True) + "\n" for x in journal).encode()


if __name__ == "__main__":
    scores, entries = run()
    print(json.dumps(scores, indent=2, sort_keys=True))
    sys.stderr.buffer.write(log_bytes(entries))
