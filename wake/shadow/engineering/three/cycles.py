"""Compare one-step rectangle checks with exact truth sets and the graph test."""

from collections import Counter, defaultdict
from itertools import combinations, product
import csv
import json
import sys

from certificate import Ledger
from evaluation import HERE, issued, old_mask, read_plans, word
from margins import decode
from series import QUIET, csv_table

OLD = "LLR" * 3
CELLS = range(9)
TAPES = tuple("".join(t) for t in product("LR", repeat=9))
PLANS = tuple(("".join(str(int(choices[j//3] == j % 3)) for j in CELLS),
               "".join(str(int((choices[j//3]+1) % 3 == j % 3)) for j in CELLS))
              for choices in product(range(3), repeat=3))
FIELDS = ("missing observations worlds nonunique_worlds first_variable first_missed tests "
          "d_variable opposite opposite_fixed_first d_missed missed_reversal "
          "first_variable_d_fixed").split()


def totals(raw, n):
    r = tuple(raw[j:j+n].count("R") for j in range(0, len(raw), n))
    c = tuple(raw[j::n].count("R") for j in range(n))
    return r, c


def first_and_d(raw):
    errors = [j for j in CELLS if OLD[j] != raw[j]]
    first = min(errors)+1 if errors else 0
    delta = tuple(sum(int(a[j])-int(b[j]) for j in errors) for a, b in PLANS)
    return first, delta


def fixed(values):
    return next(iter(values)) if len(values) == 1 else None


def check_four():
    with (HERE / "outcomes.csv").open() as f:
        records = {(r["device"], r["profile"]): r["raw"] for r in csv.DictReader(f)}
    plans, old = read_plans(), word(old_mask())
    done = 0
    ledgers = {}
    with (HERE / "joint.csv").open() as f:
        for row in csv.DictReader(f):
            if row["ledger"] != "both":
                continue
            device, profile, order = row["device"], row["profile"], row["order"]
            r, c = totals(records[device, profile], 4)
            if (r, c) not in ledgers:
                ledgers[r, c] = Ledger(list(r), list(c), "?"*16)
            ledger = ledgers[r, c]
            action = plans[QUIET if device == "silent" else profile, order]
            a, b = (f"{action[k]:016b}"[::-1] for k in ("pre", "shift1"))
            t = ledger.first(old, [i+1 for i in issued(order)])
            d = ledger.difference(old, a, b)
            possible = decode(row["support"])
            if t != fixed(set(possible)) or d != fixed({v for vs in possible.values() for v in vs}):
                raise ValueError(("4x4 certificate disagreement", row, t, d))
            done += 1
    if done != 8592:
        raise ValueError("missing 4x4 cases")
    return done


def evidence(unseen):
    # Individual receipt mask is fixed here. Group by *only* what was observed.
    visible = [j for j in CELLS if j not in unseen]
    groups = defaultdict(list)
    for raw in TAPES:
        shown = "".join(raw[j] for j in visible)
        groups[COUNTS[raw], shown].append(raw)
    for ((r, c), _), choices in groups.items():
        seen = "".join("?" if j in unseen else choices[0][j] for j in CELLS)
        yield r, c, seen, choices


COUNTS = {raw: totals(raw, 3) for raw in TAPES}
EXPECTED = {raw: first_and_d(raw) for raw in TAPES}


def review(r, c, seen, choices, tally, examples, cache):
    reference = choices[0]  # lexicographically smallest compatible tape
    changes = {raw: {j for j in CELLS if raw[j] != reference[j]} for raw in choices}
    # With both margins fixed, precisely four different entries form a rectangle.
    local = [raw for raw in choices if len(changes[raw]) in (0, 4)]
    observed_t = {EXPECTED[raw][0] for raw in choices}
    local_t = {EXPECTED[raw][0] for raw in local}
    ledger = Ledger(list(r), list(c), seen)
    if (ledger.tape not in changes or ledger.variable != set().union(*changes.values())
            or ledger.first(OLD) != fixed(observed_t)):
        raise ValueError(("graph disagreement", seen, r, c, choices))
    # For a fixed tape and graph every policy has the same computational input.
    signature = ledger.tape, ledger.arcs
    if signature not in cache:
        cache[signature] = tuple(ledger.difference(OLD, a, b) for a, b in PLANS)
    predictions = cache[signature]
    weight = len(choices)
    tally.update(observations=1, worlds=weight, nonunique_worlds=weight * (weight > 1),
                 first_variable=weight * (len(observed_t) > 1),
                 first_missed=weight * (len(observed_t) > 1 and len(local_t) == 1),
                 tests=weight*len(PLANS))
    if weight == 1:
        if EXPECTED[reference][1] != predictions:
            raise ValueError("singleton gain disagreement")
        return
    for i, (a, b) in enumerate(PLANS):
        values = {EXPECTED[y][1][i] for y in choices}
        square_values = {EXPECTED[y][1][i] for y in local}
        if fixed(values) != predictions[i]:
            raise ValueError(("gain disagreement", seen, r, c, a, b, values))
        opposite = min(values) < 0 < max(values)
        missed = len(values) > 1 and len(square_values) == 1
        flags = dict(d_variable=len(values) > 1, opposite=opposite,
                     opposite_fixed_first=opposite and len(observed_t) == 1,
                     d_missed=missed, missed_reversal=missed and opposite,
                     first_variable_d_fixed=len(observed_t) > 1 and len(values) == 1)
        for field, flag in flags.items():
            tally[field] += weight * flag
            if flag and field in examples and examples[field] is None:
                alternatives = [dict(raw=y, first=EXPECTED[y][0], difference=EXPECTED[y][1][i],
                                     local=y in local) for y in choices]
                examples[field] = dict(seen=seen, rounds=r, stations=c, old=OLD,
                                       hold=a, control=b, alternatives=alternatives)


def run():
    examples = dict.fromkeys(("missed_reversal", "opposite_fixed_first", "first_variable_d_fixed"))
    stats, cache = [], {}
    for missing in range(10):
        tally = Counter(missing=missing)
        for places in combinations(CELLS, missing):
            for r, c, seen, choices in evidence(places):
                review(r, c, seen, choices, tally, examples, cache)
        stats.append([tally[k] for k in FIELDS])
    examples["four_by_four_checked"] = check_four()
    return {"cycle_stats.csv": csv_table(" ".join(FIELDS), stats),
            "loop.json": json.dumps(examples, indent=2, sort_keys=True) + "\n"}


if __name__ == "__main__":
    sys.stdout.write(run()[sys.argv[1]])
