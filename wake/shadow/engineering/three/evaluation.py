"""Reveal test outcomes, replay delayed returns, and grade immutable decisions."""

from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
import csv
import json
import sys

from firstloss import score
from series import ORDERS, QUIET, STATIONS, csv_table, dispatch, meters, profiles, queue

HERE = Path(__file__).resolve().parent
ALL = (1 << 16) - 1
VISIBLE = {"full": ALL, "stripe": sum(1 << j for j in range(16) if (j // 4 + j % 4) % 2 == 0),
           "lost": 0}
BLIND = ("pre", "shift1", "shift2", "shift3", "inline")


def bits(word):
    """Bit 4*r+i denotes station i of round r, both zero-based."""
    return sum(1 << j for j, char in enumerate(word) if char in "R1")


def word(mask):
    return "".join("R" if mask >> j & 1 else "L" for j in range(16))


def old_mask():
    rules = json.loads((HERE / "rules.json").read_text())
    return bits("".join(rules[q]["proposal"] for q in STATIONS) * 4)


@cache
def issued(order):
    return tuple(4*r + STATIONS.index(q) for r in range(4) for q in queue(order, r))


def read_plans():
    plans = defaultdict(Counter)
    with (HERE / "decisions.csv").open() as file:
        for row in csv.DictReader(file):
            part = plans[row["profile"], row["order"]]
            offset = 4 * (int(row["round"]) - 1)
            for name in BLIND:
                part[name] |= bits(row[name]) << offset
    return plans


def outcomes():
    for device in ("local", "rank"):
        for profile in profiles():
            raw = [dispatch(meters(profile, turn), device) for turn in range(4)]
            yield device, profile, bits("".join(r[q] for r in raw for q in STATIONS))
    base = old_mask()
    for j in range(16):
        yield "silent", f"s{j+1:02}", base ^ (1 << j)


def streams(devices, plans):
    for device, profile, truth in devices:
        for order in ORDERS:
            key = QUIET if device == "silent" else profile
            yield device, profile, order, truth, plans[key, order]


def post_scope(seen_errors):
    active = holds = 0
    for r in range(4):
        holds |= active << (4*r)
        active |= (seen_errors >> (4*r)) & 15
    return holds


def timing(first, indices, errors, policy, visible, count):
    if not first:
        count["clean"] += 1
        return
    j = indices[first-1]
    if policy["pre"] >> j & 1:
        count["early"] += 1
        while j >= 4 and policy["pre"] >> (j-4) & 1:
            j -= 4
        count[f"lead{first - 4*(j//4)}"] += 1
    elif policy["inline"] >> j & 1:
        count["onsite"] += 1
    elif visible >> j & 1:
        count["post_T"] += 1
    elif visible & errors:
        count["post_later"] += 1
    else:
        count["unseen"] += 1


def categories(low, high):
    if low > 0:
        return "positive"
    if high < 0:
        return "negative"
    return "tie" if low == high else "ambiguous"


def intervals(base, raw, first, indices, policy, visible, errors, count):
    a, b = policy["pre"], policy["shift1"]
    statements = [{"proposal": base[j], "outcome": raw[j] if visible >> j & 1 else None,
                   "hold": bool(a >> j & 1)} for j in indices]
    left = score(statements)
    right = score([dict(row, hold=bool(b >> j & 1)) for row, j in zip(statements, indices)])
    possible = left["first"] + ([0] if left["may_be_clean"] else [])
    count["runs"] += 1
    count["first_options"] += len(possible)
    count["first_fixed"] += len(possible) == 1
    count["maybe_clean"] += left["may_be_clean"]
    count["hidden_loss"] += bool(first and left["may_be_clean"])
    count["earlier_hidden"] += bool(first and not (visible >> indices[first-1] & 1)
                                    and errors & visible)
    given = left["saved"] - right["saved"]
    naive = given - (b & ~visible).bit_count(), given + (a & ~visible).bit_count()
    paired = given - (b & ~a & ~visible).bit_count(), given + (a & ~b & ~visible).bit_count()
    truth = (a & errors).bit_count() - (b & errors).bit_count()
    if not (first in possible and naive[0] <= paired[0] <= truth <= paired[1] <= naive[1]):
        raise ValueError("true first loss or advantage excluded")
    for name, (lo, hi) in (("naive", naive), ("paired", paired)):
        count[name + "_width"] += hi - lo
        count[name + "_" + categories(lo, hi)] += 1
    count["narrower"] += paired != naive


def summary(data, keys, columns):
    return csv_table(keys + " " + " ".join(columns),
                     ((*key, *(v[k] for k in columns)) for key, v in sorted(data.items())))


def evaluate():
    devices, plans, old = list(outcomes()), read_plans(), old_mask()
    base = word(old)
    stats, times, limits = (defaultdict(Counter) for _ in range(3))
    for device, _, order, truth, policy in streams(devices, plans):
        indices = issued(order)
        errors = old ^ truth
        first = next((i for i, j in enumerate(indices, 1) if errors >> j & 1), 0)
        first_bit = 1 << indices[first-1] if first else 0
        raw = word(truth)
        for feedback, visible in VISIBLE.items():
            key = device, feedback
            timing(first, indices, errors, policy, visible, times[key])
            intervals(base, raw, first, indices, policy, visible, errors, limits[key])
            actions = dict(policy, after=post_scope(visible & errors), all=ALL, none=0)
            for method, mask in actions.items():
                tally = stats[device, feedback, method]
                saved = (mask & errors).bit_count()
                cost = mask.bit_count() - saved
                tally.update(runs=1, clean=int(not first), withheld=mask.bit_count(),
                             correct=16-errors.bit_count(), wrong=errors.bit_count(),
                             saved=saved, cost=cost, retained=16-errors.bit_count()-cost,
                             left_wrong=errors.bit_count()-saved, first_stopped=int(bool(mask & first_bit)),
                             clean_holds=mask.bit_count() if not first else 0, unanswered=0,
                             pending=16-visible.bit_count(), known_saved=(mask & errors & visible).bit_count(),
                             known_cost=(mask & ~errors & visible).bit_count())
    outcomes_table = csv_table("device profile raw",
                               ((d, p, word(y)) for d, p, y in devices))
    columns = ("runs clean correct wrong withheld saved cost retained left_wrong first_stopped "
               "clean_holds unanswered pending known_saved known_cost").split()
    timing_cols = "clean early onsite post_T post_later unseen".split() + [f"lead{i}" for i in range(1, 17)]
    limit_cols = ("runs first_options first_fixed maybe_clean hidden_loss earlier_hidden narrower "
                  "naive_width paired_width naive_positive naive_negative naive_tie naive_ambiguous "
                  "paired_positive paired_negative paired_tie paired_ambiguous").split()
    return {"outcomes.csv": outcomes_table,
            "series_scores.csv": summary(stats, "device feedback method", columns),
            "timing.csv": summary(times, "device feedback", timing_cols),
            "intervals.csv": summary(limits, "device feedback", limit_cols)}


if __name__ == "__main__":
    sys.stdout.write(evaluate()[sys.argv[1]])
