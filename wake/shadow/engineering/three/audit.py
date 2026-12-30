"""Independent finite oracles. No calls into the prediction or scoring code."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, permutations, product
from math import prod
from pathlib import Path
import csv
import json

BASE = Path(__file__).resolve().parent
NAMES = "ABCD"
EXPECTED = "LLRR" * 4
PATHS = ("0000", "2468", "0247", "0077", "2300", "0700")
ORDERS = tuple("".join(p) for p in permutations(NAMES))


def require(test, detail):
    if not test:
        raise ValueError(detail)


def rows(name):
    with (BASE / name).open() as f:
        yield from csv.DictReader(f)


def check_table(name, key_names, values):
    remaining = dict(values)
    for row in rows(name):
        key = tuple(row.pop(k) for k in key_names.split())
        target = remaining.pop(key)
        require(set(target) <= row.keys(), (name, key, "missing columns"))
        for k, value in row.items():
            require(int(value) == target[k], (name, key, k, value, target[k]))
    require(not remaining, (name, "missing rows"))


def patterns():
    yield "0000"
    for changed in (1, 2):
        for stations in combinations(range(4), changed):
            for versions in product("12345", repeat=changed):
                codes = ["0"] * 4
                for i, v in zip(stations, versions):
                    codes[i] = v
                yield "".join(codes)


def hidden():
    # Derive the rank from pairwise comparisons, then build a second raw tape.
    data = {}
    for profile in patterns():
        local = rank = ""
        for r in range(4):
            shift = [int(PATHS[int(k)][r]) for k in profile]
            times = [4+shift[0], 5+shift[1], 10-shift[2], 11-shift[3]]
            for i, t in enumerate(times):
                precede = sum((s, j) < (t, i) for j, s in enumerate(times))
                local += "LR"[t >= 8]
                rank += "LR"[precede >= 2]
        data["local", profile] = local
        data["rank", profile] = rank
    for i, value in enumerate(EXPECTED):
        other = "R" if value == "L" else "L"
        data["silent", f"s{i+1:02}"] = EXPECTED[:i] + other + EXPECTED[i+1:]
    return data


def scopes(profile):
    on = {4*r+i for i, k in enumerate(profile) for r in range(4) if PATHS[int(k)][r] != "0"}
    prior = {j+4 for j in on if j < 12}
    result = {"inline": on, "pre": prior}
    for delta in (1, 2, 3):
        result[f"shift{delta}"] = {4*(j//4) + (j+delta) % 4 for j in prior}
    return result


def check_blind(data):
    past = json.loads((BASE / "training.json").read_text())
    rules = json.loads((BASE / "rules.json").read_text())
    for i, key in enumerate(NAMES):
        values = [record[key] for record in past]
        centre = (4, 5, 10, 11)[i]
        require(values == [[v, EXPECTED[i]] for v in range(centre-1, centre+2)], "old data")
        require(rules[key] == dict(proposal=EXPECTED[i], low=centre-1, high=centre+1), "rule")
    expected = {(p, order, r) for p in patterns() for order in ORDERS for r in range(4)}
    require(len(expected) == 16416, "workloads")
    for row in rows("decisions.csv"):
        p, order, r = row["profile"], row["order"], int(row["round"]) - 1
        expected.remove((p, order, r))
        for method, chosen in scopes(p).items():
            code = "".join(str(int(i in chosen)) for i in range(4*r, 4*r+4))
            require(row[method] == code, ("blind", row))
    require(not expected, "incomplete records")
    remaining = dict(data)
    for row in rows("outcomes.csv"):
        require(row["raw"] == remaining.pop((row["device"], row["profile"])), row)
    require(not remaining, "incomplete raw outcomes")


def chronology(order):
    return [4*r + NAMES.index(order[(j+r) % 4]) for r in range(4) for j in range(4)]


def coverage(stats, masks, wrong, known, first, device, feedback, weight):
    for method, hold in masks.items():
        s = stats[device, feedback, method]
        fields = dict(runs=1, clean=int(first is None), correct=16-len(wrong), wrong=len(wrong),
                      withheld=len(hold), saved=len(hold & wrong), cost=len(hold - wrong),
                      retained=16-len(hold | wrong), left_wrong=len(wrong - hold),
                      first_stopped=int(first in hold), clean_holds=len(hold) if not wrong else 0,
                      unanswered=0, pending=16-len(known), known_saved=len(hold & wrong & known),
                      known_cost=len((hold & known) - wrong))
        for k, n in fields.items():
            s[k] += weight*n


def bookkeep(when, uncertainty, masks, wrong, known, order):
    issued = chronology(order)
    bad = wrong & known
    t = next((j for j in issued if j in wrong), None)
    if t is None:
        when["clean"] += 1
    elif t in masks["pre"]:
        when["early"] += 1
        onset = max(j//4 + 1 for j in range(t % 4, t, 4) if j not in masks["pre"])
        when[f"lead{issued.index(t)+1-4*onset}"] += 1
    elif t in masks["inline"]:
        when["onsite"] += 1
    else:
        when["post_T" if t in bad else "post_later" if bad else "unseen"] += 1
    cutoff = min((issued.index(j) for j in bad), default=16)
    possibilities = 1 + sum(j not in known for j in issued[:cutoff])
    uncertainty.update(runs=1, first_options=possibilities, first_fixed=int(possibilities == 1),
                       maybe_clean=int(not bad), hidden_loss=int(bool(wrong) and not bad),
                       earlier_hidden=int(bool(bad) and t not in known))


def uncertainty_width(count, masks, wrong, known):
    a, b = masks["pre"], masks["shift1"]
    missing = set(range(16)) - known
    known_delta = len(a & wrong & known) - len(b & wrong & known)
    # Accumulate all possible paired differences, retaining both choices per missing cell.
    options = {known_delta}
    for j in missing:
        coef = int(j in a) - int(j in b)
        options |= {x+coef for x in options}
    pairs = (min(options), max(options))
    separate = (known_delta-len(missing & b), known_delta+len(missing & a))
    count["narrower"] += 24 * (separate != pairs)
    for prefix, (lo, hi) in (("paired", pairs), ("naive", separate)):
        count[prefix+"_width"] += 24 * (hi-lo)
        sign = "positive" if lo > 0 else "negative" if hi < 0 else "tie" if hi == lo else "ambiguous"
        count[prefix+"_"+sign] += 24


def check_runs(data):
    stats, times, limits = (defaultdict(Counter) for _ in range(3))
    full = set(range(16))
    stripe = {0, 2, 5, 7, 8, 10, 13, 15}
    for (device, p), tape in data.items():
        wrong = {j for j in full if tape[j] != EXPECTED[j]}
        masks = scopes(p if device != "silent" else "0000")
        masks.update(all=full, none=set())
        firsts = Counter(next((j for j in chronology(order) if j in wrong), None) for order in ORDERS)
        for feedback, known in (("full", full), ("stripe", stripe), ("lost", set())):
            k = (device, feedback)
            masks["after"] = {j for j in full if any(i < j and i % 4 == j % 4 for i in wrong & known)}
            uncertainty_width(limits[k], masks, wrong, known)
            for first, n in firsts.items():
                coverage(stats, masks, wrong, known, first, device, feedback, n)
            for order in ORDERS:
                bookkeep(times[k], limits[k], masks, wrong, known, order)
    check_table("series_scores.csv", "device feedback method", stats)
    check_table("timing.csv", "device feedback", times)
    check_table("intervals.csv", "device feedback", limits)


# Margins are checked by constructing only groups with the specified R counts.
# Join independent groups by taking the earlier loss and adding their gains.

BATCH = tuple(frozenset(range(i*4, i*4+4)) for i in range(4))
SITE = tuple(frozenset(range(i, 16, 4)) for i in range(4))
RIGHT = frozenset(i for i in range(16) if EXPECTED[i] == "R")


def signature(tape):
    return [[sum(tape[j] == "R" for j in group) for group in partition]
            for partition in (BATCH, SITE)]


@lru_cache(maxsize=512)
def factors(tape, mode):
    if mode == "none":
        return tuple((frozenset(), frozenset((i,))) for i in range(16))
    r, c = signature(tape)
    groups, sizes = (SITE, c) if mode == "station" else (BATCH, r)
    choices = [tuple(frozenset(q) for q in combinations(group, k))
               for group, k in zip(groups, sizes)]
    if mode != "both":
        return tuple(tuple((RIGHT & g) ^ y for y in options) for g, options in zip(groups, choices))
    allowed = []
    for cells in product(*choices):
        raw = frozenset().union(*cells)
        if all(len(g & raw) == n for g, n in zip(SITE, c)):
            allowed.append(RIGHT ^ raw)
    return (tuple(allowed),)


def joint_options(tape, mode, a, b, order):
    where = {j: i+1 for i, j in enumerate(chronology(order))}
    options = {(17, 0)}
    groups = factors(tape, mode)
    for group in groups:
        terms = {(min((where[j] for j in errors), default=17),
                  len(errors & a)-len(errors & b)) for errors in group}
        options = {(min(t, v), d+w) for t, d in options for v, w in terms}
    return {(t % 17, d) for t, d in options}, prod(map(len, groups))


def joint_stats(pairs, tapes):
    tags = {t for t, _ in pairs}
    values = {d for _, d in pairs}
    lo, hi = min(values), max(values)
    sign = "tie" if values == {0} else "positive" if lo > 0 else "negative" if hi < 0 else "ambiguous"
    change = any(d > 0 for d in values) and any(d < 0 for d in values)
    return dict(runs=1, tapes=tapes, unique_tape=int(tapes == 1), first_options=len(tags),
                first_fixed=int(len(tags) == 1), can_clean=int(0 in tags), d_width=hi-lo,
                d_fixed=int(len(values) == 1), **{sign: 1},
                positive_open_first=int(sign == "positive" and len(tags) > 1),
                opposite=int(change), fixed_first_opposite=int(change and len(tags) == 1),
                d_gaps=int(set(range(lo, hi+1)) != values),
                non_cartesian=int(len(pairs) != len(tags)*len(values)))


def verify_example(example, pairs, key, tape, a, b):
    device, profile, order = key
    require((example["device"], example["profile"], example["order"]) == key, ("choice", key))
    require(example["totals"] == signature(tape) and example["generated"]["raw"] == tape, key)
    require({(int(t), d) for t, ds in example["possible"].items() for d in ds} == pairs, key)
    for field in ("generated", "min_t", "max_t", "min_d", "max_d"):
        item = example[field]
        alt = item["raw"]
        require(signature(alt) == signature(tape), "different totals")
        wrong = {j for j in range(16) if alt[j] != EXPECTED[j]}
        first = next((k for k, j in enumerate(chronology(order), 1) if j in wrong), 0)
        d = len(wrong & a) - len(wrong & b)
        require((item["first"], item["d"]) == (first, d) and (first, d) in pairs, field)
        if field != "generated":
            i = 0 if field.endswith("_t") else 1
            fn = min if field.startswith("min") else max
            require((first, d)[i] == fn(p[i] for p in pairs), "extremum")


def check_margins(data):
    examples = json.loads((BASE / "witnesses.json").read_text())
    require(set(examples) == {"positive_open_first", "opposite", "fixed_first_opposite", "d_gaps"},
            "witness keys")
    stats = defaultdict(Counter)
    expected = {(d, p, q, m) for d, p in data for q in ORDERS
                for m in ("none", "round", "station", "both")}
    require(len(expected) == 34368, "joint denominator")
    for row in rows("joint.csv"):
        device, p, order, mode = (row[k] for k in ("device", "profile", "order", "ledger"))
        key = device, p, order
        expected.remove((*key, mode))
        tape = data[device, p]
        sets = scopes(p if device != "silent" else "0000")
        a, b = sets["pre"], sets["shift1"]
        pairs, tapes = joint_options(tape, mode, a, b, order)
        packed = [0] * 17
        for t, d in pairs:
            packed[t] += 2 ** (d+6)
        require(len(row["support"]) == 68 and int(row["tapes"]) == tapes and
                int(row["support"], 16) == sum(v << (16*(16-t)) for t, v in enumerate(packed)),
                ("joint", key, mode))
        metrics = joint_stats(pairs, tapes)
        stats[device, mode].update(metrics)
        if mode == "both":
            for field in list(examples):
                if metrics[field]:
                    verify_example(examples.pop(field), pairs, key, tape, a, b)
    require(not expected and all(v is None for v in examples.values()), "joint records")
    check_table("bounds.csv", "device ledger", stats)


# Independently generate ternary observation patterns and fill their holes.
SMALL = "LLRLLRLLR"


@lru_cache(maxsize=512)
def small_truth(tape):
    bad = [i for i in range(9) if tape[i] != SMALL[i]]
    trial = []
    for stations in product(range(3), repeat=3):
        stopped = {3*r+k for r, k in enumerate(stations)}
        rotated = {3*r+(k+1) % 3 for r, k in enumerate(stations)}
        trial.append(len(stopped.intersection(bad))-len(rotated.intersection(bad)))
    return min(bad, default=-1)+1, tuple(trial)


def small_counts(tape):
    r = [0, 0, 0]
    c = [0, 0, 0]
    for j, value in enumerate(tape):
        if value == "R":
            r[j//3] += 1
            c[j % 3] += 1
    return tuple(r), tuple(c)


def square_neighbours(raw, shown):
    neighbours = {raw}
    for r1, r2 in combinations(range(3), 2):
        for c1, c2 in combinations(range(3), 2):
            square = (3*r1+c1, 3*r1+c2, 3*r2+c1, 3*r2+c2)
            if not all(shown[x] == "?" for x in square):
                continue
            if "".join(raw[x] for x in square) not in ("RLLR", "LRRL"):
                continue
            other = list(raw)
            for x in square:
                other[x] = "R" if raw[x] == "L" else "L"
            neighbours.add("".join(other))
    return neighbours


def check_loop_example(entry, key):
    if entry is None:
        raise ValueError(("missing example", key))
    alternatives = []
    expanded = product(*(x if x != "?" else "LR" for x in entry["seen"]))
    for row in expanded:
        tape = "".join(row)
        if small_counts(tape) != (tuple(entry["rounds"]), tuple(entry["stations"])):
            continue
        if not alternatives:
            adjacent = square_neighbours(tape, entry["seen"])
        error = [i for i in range(9) if SMALL[i] != tape[i]]
        delta = sum(int(entry["hold"][i]) - int(entry["control"][i]) for i in error)
        alternatives.append(dict(raw=tape, first=small_truth(tape)[0], difference=delta,
                                 local=tape in adjacent))
    require(entry["alternatives"] == alternatives and entry["old"] == SMALL, key)
    firsts = {a["first"] for a in alternatives}
    gains = {a["difference"] for a in alternatives}
    local = {a["difference"] for a in alternatives if a["local"]}
    if key == "missed_reversal":
        require(min(gains) < 0 < max(gains) and len(local) == 1, key)
    elif key == "opposite_fixed_first":
        require(min(gains) < 0 < max(gains) and len(firsts) == 1, key)
    else:
        require(len(gains) == 1 and len(firsts) > 1, key)


def check_small():
    results = defaultdict(Counter)
    for shown in product("LR?", repeat=9):
        k = shown.count("?")
        tally = results[(str(k),)]
        compatible = defaultdict(list)
        for completion in product(*(v if v != "?" else "LR" for v in shown)):
            tape = "".join(completion)
            compatible[small_counts(tape)].append(tape)
        tally.update(worlds=2**k, observations=len(compatible), tests=27*2**k)
        for tapes in compatible.values():
            n = len(tapes)
            if n < 2:
                continue
            direct = square_neighbours(min(tapes), shown)
            require(direct.issubset(tapes), "invalid square exchange")
            truth = [small_truth(y) for y in tapes]
            nearby = [small_truth(y) for y in direct]
            varying_first = len({t for t, _ in truth}) > 1
            tally["nonunique_worlds"] += n
            tally["first_variable"] += n * varying_first
            tally["first_missed"] += n * (varying_first and len({t for t, _ in nearby}) == 1)
            for i in range(27):
                values = [ds[i] for _, ds in truth]
                variable = min(values) != max(values)
                reversal = min(values) < 0 < max(values)
                missed = variable and len({ds[i] for _, ds in nearby}) == 1
                tally["d_variable"] += n * variable
                tally["opposite"] += n * reversal
                tally["opposite_fixed_first"] += n * (reversal and not varying_first)
                tally["d_missed"] += n * missed
                tally["missed_reversal"] += n * (missed and reversal)
                tally["first_variable_d_fixed"] += n * (varying_first and not variable)
    check_table("cycle_stats.csv", "missing", results)
    require(sum(t["tests"] for t in results.values()) == 7077888, "comparison count")
    examples = json.loads((BASE / "loop.json").read_text())
    require(examples.pop("four_by_four_checked") == 8592, "large comparisons")
    for key in ("missed_reversal", "opposite_fixed_first", "first_variable_d_fixed"):
        if sum(t[key] for t in results.values()):
            check_loop_example(examples[key], key)
        else:
            require(examples[key] is None, key)


def audit():
    data = hidden()
    check_blind(data)
    check_runs(data)
    print("Independent chronology, timing, raw tapes and paired bounds passed.", flush=True)
    check_margins(data)
    print("Independent conditional allocations and all 34368 joint supports passed.", flush=True)
    check_small()
    print("Independent enumeration of returns and explicit rectangle flips passed.", flush=True)


if __name__ == "__main__":
    audit()
