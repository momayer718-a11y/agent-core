"""Finite-state settlement experiment on ordinary ultimately periodic work."""

from collections import Counter, defaultdict
from itertools import product
import json
import sys

from driver import HERE, first_difference, serialize
from machine import MIXED, BATCHES, DEVICES, charges, csv_text, digits, first_error, impact, reverse
from scoring import activity, truth_line

WIDTHS = range(1, 7)
HORIZON = 181
MIRROR = {q: reverse(q) for q in BATCHES}
FIELDS = ("runs clean t_runs choices wrong early_ok early_wrong missed late clean_called "
          "false_stop lead identical_use cancelled delayed").split()


def templates():
    for first in MIXED:
        for n in (1, 2, 3):
            for p in product(BATCHES, repeat=n):
                if n == 1 or len(set(p)) > 1:
                    yield first, "".join(p)


def split(rule, initial, period, width, phase):
    """Predict two bill amounts up to the first separating closed window.

    No inventory, real route, T or intervention outcome is an input.
    A repeated pair of states at the same periodic position is a finite proof.
    """
    a = b = rule["start"]
    at = 0
    visited = {}
    span = 1 if phase else width
    while True:
        if at:
            key = (a, b, (at-1) % len(period))
            if key in visited:
                return dict(at=0, repeat=[visited[key], at])
            visited[key] = at
        begin = at
        left = right = 0
        for _ in range(span):
            q = initial if at == 0 else period[(at-1) % len(period)]
            fee, a = rule["table"][a][q]
            other, b = rule["table"][b][MIRROR[q]]
            left += fee[0]
            right += other[0]
            at += 1
        if at > HORIZON:
            raise ValueError("recurrence bound exceeded")
        if left != right:
            return dict(at=at, begin=begin, amounts=[left, right])
        span = width


def identify(clue, receipt):
    if clue["at"] == 0:
        return None
    if receipt not in clue["amounts"]:
        raise ValueError("real demand outside both predictions")
    return clue["amounts"].index(receipt)


def update(stats, k, first, t, actual, vote_counts):
    n = sum(vote_counts.values())
    stats["runs"] += n
    stats["clean" if not t else "t_runs"] += n
    if not first:
        stats["identical_use"] += n
    elif not k:
        stats["cancelled"] += n
    elif k > first:
        stats["delayed"] += n
    if not k:
        stats["missed"] += n*bool(t)
        return
    right = vote_counts[actual]
    wrong = n - right
    stats["choices"] += n
    stats["wrong"] += wrong
    if not t:
        stats["clean_called"] += n
        stats["false_stop"] += n*(k < HORIZON)
    elif k >= t:
        stats["late"] += n
        stats["missed"] += n
    else:
        stats["early_ok"] += right
        stats["lead"] += right * (t-k)
        stats["early_wrong"] += wrong
        stats["missed"] += wrong
        stats["false_stop"] += wrong


def score_template(device, rule, initial, period, counts, examples):
    s = initial + (period * HORIZON)[:HORIZON-1]
    bills = [charges(device, line) for line in (s, reverse(s))]
    labels = [impact(device, s, r, "single") for r in (0, 1)]
    times = [first_error(s, tape, 10, rule) for tape in bills]
    row = dict(device=device, initial=initial, period=period, T0=times[0], T1=times[1],
               word_split=first_difference(s, reverse(s)), bill_split=first_difference(*bills))
    votes = {}
    for width in WIDTHS:
        pair = [split(rule, initial, period, width, phase) for phase in (0, 1)]
        joined = min(pair, key=lambda item: item["at"] or HORIZON+1)
        if (device, initial, period, width) in (("pair", "1", "7", 2), ("switch", "1", "211", 3)):
            examples[device] = dict(initial=initial, period=period, T=times,
                                    first_12=[digits(tape[:12]) for tape in bills],
                                    width=width, phase0=pair[0], phase1=pair[1])
        for phase, clue in zip(("p0", "p1", "both"), [*pair, joined], strict=True):
            k = clue["at"]
            row[f"w{width}_{phase}"] = k
            if k not in votes:
                mixed = [activity(s, flip, side, k) for flip, side in product(range(2), repeat=2)]
                votes[k] = {label: Counter(v[i] for v in mixed)
                            for i, label in enumerate(("last", "busy", "name"))}
            for label, tape, t in zip(labels, bills, times, strict=True):
                actual = truth_line(label)
                # Use only the receipt at the separating boundary to choose.
                receipt = sum(tape[clue["begin"]:k]) if k else None
                selected = identify(clue, receipt)
                actions = {"state": Counter({selected: 4}), **votes[k]}
                for method, distribution in actions.items():
                    update(counts[device, width, phase, method], k, row["bill_split"],
                           t, actual, distribution)
    return row


def run():
    rules = json.loads((HERE / "states.json").read_text())
    counts, examples = defaultdict(Counter), {}
    results = [score_template(d, rules[d], initial, p, counts, examples)
               for d in DEVICES for initial, p in templates()]
    for v in counts.values():
        if v["runs"] != 27264 or v["early_ok"] + v["missed"] != v["t_runs"]:
            raise ValueError("settlement denominator")
    summaries = csv_text("device width phase method " + " ".join(FIELDS),
                         ((*key, *(t[k] for k in FIELDS)) for key, t in sorted(counts.items())))
    activity.cache_clear()
    return {"periods.csv": serialize(results), "settlement.csv": summaries,
            "twins.json": json.dumps(examples, indent=2, sort_keys=True) + "\n"}


if __name__ == "__main__":
    sys.stdout.write(run()[sys.argv[1]])
