"""Tight joint supports from anonymous raw counts, never sent to the observer."""

from collections import defaultdict, Counter
from functools import cache
import json
import sys

from evaluation import ALL, categories, issued, old_mask, outcomes, read_plans, summary, word
from series import ORDERS, QUIET, csv_table

MODES = ("none", "round", "station", "both")
OFFSET = 6  # At most two flags in each of three rounds after the first.
MEASURES = ("runs tapes unique_tape first_options first_fixed can_clean d_width d_fixed "
            "positive negative tie ambiguous positive_open_first opposite fixed_first_opposite "
            "d_gaps non_cartesian").split()


def totals(raw):
    rounds = tuple((raw & (15 << (4*i))).bit_count() for i in range(4))
    stations = tuple((raw & (0x1111 << i)).bit_count() for i in range(4))
    return rounds, stations


def index_tapes():
    db = {mode: defaultdict(list) for mode in MODES[1:]}
    for raw in range(ALL+1):
        r, c = totals(raw)
        db["round"][r].append(raw)
        db["station"][c].append(raw)
        db["both"][r, c].append(raw)
    return db


def gain(errors, a, b):
    return (errors & a).bit_count() - (errors & b).bit_count()


def first_batch(errors):
    if not errors:
        return 0
    lowest = (errors & -errors).bit_length() - 1
    return errors & (15 << (4*(lowest//4)))


@cache
def position(order, batch):
    return next((i for i, j in enumerate(issued(order), 1) if batch >> j & 1), 0)


def free_support(order, a, b):
    # Given T, all later errors are independently optional.
    possible = [1 << OFFSET] + [0] * 16
    lo = hi = 0
    for t, j in reversed(list(enumerate(issued(order), 1))):
        delta = ((a >> j) & 1) - ((b >> j) & 1)
        possible[t] = ((1 << (hi-lo+1)) - 1) << (lo + delta + OFFSET)
        lo += min(0, delta)
        hi += max(0, delta)
    return possible


def compress(candidates, old, a, b):
    # Preserve every station that could be first under a different issue order.
    grouped = defaultdict(int)
    for raw in candidates:
        err = raw ^ old
        grouped[first_batch(err)] |= 1 << (gain(err, a, b) + OFFSET)
    return grouped


def support(order, grouped):
    possible = [0] * 17
    for batch, values in grouped.items():
        possible[position(order, batch)] |= values
    return possible


def encode(possible):
    return "".join(f"{v:04x}" for v in possible)


def decode(code):
    """Read joint.csv. Each nonempty key T maps to precisely the possible D's."""
    return {t: [v-OFFSET for v in range(2*OFFSET+1) if mask >> v & 1]
            for t in range(17) if (mask := int(code[4*t:4*t+4], 16))}


def measure(possible, count):
    masks = [v for v in possible if v]
    all_values = 0
    for v in masks:
        all_values |= v
    lo = (all_values & -all_values).bit_length() - 1 - OFFSET
    hi = all_values.bit_length() - 1 - OFFSET
    opposite = lo < 0 < hi
    return dict(runs=1, tapes=count, unique_tape=int(count == 1), first_options=len(masks),
                first_fixed=int(len(masks) == 1), can_clean=int(bool(possible[0])),
                d_width=hi-lo, d_fixed=int(hi == lo), **{categories(lo, hi): 1},
                positive_open_first=int(lo > 0 and len(masks) > 1), opposite=int(opposite),
                fixed_first_opposite=int(opposite and len(masks) == 1),
                d_gaps=int(all_values.bit_count() != hi-lo+1),
                non_cartesian=int(any(v != all_values for v in masks)))


def witness(device, profile, order, old, raw, a, b, candidates, possible):
    def outcome(y):
        errors = y ^ old
        return dict(raw=word(y), first=position(order, first_batch(errors)), d=gain(errors, a, b))

    choices = [outcome(y) for y in candidates]
    return dict(device=device, profile=profile, order=order, totals=totals(raw),
                generated=outcome(raw), possible=decode(encode(possible)),
                min_d=min(choices, key=lambda p: p["d"]), max_d=max(choices, key=lambda p: p["d"]),
                min_t=min(choices, key=lambda p: p["first"]), max_t=max(choices, key=lambda p: p["first"]))


def run():
    plans, old, index = read_plans(), old_mask(), index_tapes()
    counts = defaultdict(Counter)
    examples = dict.fromkeys(("positive_open_first", "opposite", "fixed_first_opposite", "d_gaps"))
    evidence = []
    for device, profile, raw in outcomes():
        p = QUIET if device == "silent" else profile
        pairs = {(plans[p, order]["pre"], plans[p, order]["shift1"]) for order in ORDERS}
        if len(pairs) != 1:
            raise ValueError("order-dependent scopes")
        a, b = pairs.pop()
        if a.bit_count() != b.bit_count() or a.bit_count() > OFFSET:
            raise ValueError("out of scope")
        r, c = totals(raw)
        keys = {"round": r, "station": c, "both": (r, c)}
        true_value = gain(raw ^ old, a, b)
        for mode in MODES:
            if mode != "none":
                candidates = index[mode][keys[mode]]
                grouped = compress(candidates, old, a, b)
                count = len(candidates)
            else:
                count = ALL + 1
            for order in ORDERS:
                possible = free_support(order, a, b) if mode == "none" else support(order, grouped)
                t = position(order, first_batch(raw ^ old))
                if not (possible[t] >> (true_value + OFFSET) & 1):
                    raise ValueError("true pair excluded")
                metrics = measure(possible, count)
                counts[device, mode].update(metrics)
                evidence.append((device, profile, order, mode, count, encode(possible)))
                if mode == "both":
                    for name in examples:
                        if metrics[name] and examples[name] is None:
                            examples[name] = witness(device, profile, order, old, raw, a, b,
                                                     candidates, possible)
    return {"bounds.csv": summary(counts, "device ledger", MEASURES),
            "joint.csv": csv_table("device profile order ledger tapes support", evidence),
            "witnesses.json": json.dumps(examples, sort_keys=True, indent=2) + "\n"}


if __name__ == "__main__":
    sys.stdout.write(run()[sys.argv[1]])
