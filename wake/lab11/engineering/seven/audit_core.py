"""Separate derivation by relative transitions, possible starting points and count formulas."""

from collections import Counter
import csv
from functools import lru_cache
from itertools import permutations, product
import json
from pathlib import Path
import sys

SYMBOLS = ("123", "132", "213", "231", "312", "321")
METHODS = ("rank", "mask", "swap", "reverse", "bag", "erase", "position",
           "raw", "current", "keep", "go")
ROOT = Path(__file__).resolve().parent
FULL = 8191


def expect(value, wanted, path="entry"):
    if type(value) is not type(wanted):
        raise ValueError((path, type(value), type(wanted)))
    if type(value) is dict:
        if value.keys() != wanted.keys():
            raise ValueError((path, value.keys() ^ wanted.keys()))
        return sum(expect(value[k], w, path+"/"+k) for k, w in wanted.items())
    if type(value) is list:
        if len(value) != len(wanted):
            raise ValueError((path, len(value), len(wanted)))
        return sum(expect(x, y, path+"/"+str(i)) for i, (x, y) in enumerate(zip(value, wanted)))
    if value != wanted:
        raise ValueError((path, value, wanted))
    return 1


def bare(record):
    return json.loads(json.dumps(record))


def load(name):
    return json.loads((ROOT/name).read_bytes())


def cycles(split):
    if split == "dev":
        return sorted("0"+o[0]+e[0]+o[1]+e[1]+o[2] for o in permutations("125")
                      for e in permutations("34"))
    if split != "main":
        raise ValueError("unknown group")
    # Same-parity neighbors distinguish the second class. Canonicalize rotations.
    seen = set()
    for p in permutations("012345"):
        if any((p[j] in "034") == (p[j-1] in "034") for j in range(6)):
            n = p.index("0")
            seen.add("".join(p[n:]+p[:n]))
    return sorted(seen)


def relative(a, b):
    # Which current rank occupies the port that used to have each past rank?
    return "".join(b[a.index(d)] for d in "123")


def locations(cycle, actual, stride=1, omit_last_edge=False):
    # Each possible first word defines exactly one correspondence. Work
    # on the cycle positions only, using the port-invariant relative motion.
    positions = list(range(6))
    result = [tuple(positions)]
    for a, b in zip(actual, actual[1:]):
        next_places = []
        for j in positions:
            if omit_last_edge and j == 5:
                continue
            k = (j+stride) % 6
            if relative(a, b) == relative(cycle[j], cycle[k]):
                next_places.append(k)
        positions = next_places
        result.append(tuple(positions))
    return result


def evidence(positions, short):
    states = []
    for group in positions:
        values = set(short[x] for x in group)
        if not values:
            states.append("no_map")
        elif None in values:
            states.append("missing")
        elif len(values) > 1:
            states.append("divided")
        else:
            states.append("fast" if True in values else "slow")
    return tuple(states)


def indicator(booleans):
    return int("".join("1" if flag else "0" for flag in booleans)[::-1], 2)


def execute(cycle, first):
    actual = (cycle*4)[first:first+13]
    short = [row[2] == "1" for row in cycle]
    changed = short.copy()
    changed[1], changed[2] = changed[2], changed[1]
    hidden = short.copy()
    hidden[1] = None
    forward = locations(cycle, actual)
    back = locations(cycle, actual, -1)
    derived = dict(rank=evidence(forward, short), mask=evidence(forward, hidden),
                   swap=evidence(forward, changed), reverse=evidence(back, short),
                   bag=("divided",)*13, erase=("unseen",)*13)
    truth = indicator(w[2] == "1" for w in actual)
    counts = "".join(str(len(v)) for v in forward)
    return truth, counts, actual, derived, changed != short


def fill(code, notices, now):
    result = {k: (indicator(x == "fast" for x in fields), fields) for k, fields in notices.items()}
    instant = tuple("fast" if w[int(code[2])] == "1" else "slow" for w in now)
    result["position"] = (indicator(k == "fast" for k in instant), instant)
    result["current"] = (indicator(s[int(code[0])] == "1" for s in now), ("given",)*13)
    result["go"] = FULL, ("given",)*13
    result["keep"] = 0, ("given",)*13
    return result


def reference_counts(free, stuck, held):
    # A has four preparation ticks. A tie costs three idle ticks and the first
    # processing tick. B waits three, C waits one, only on such ties.
    return ((free, held, stuck, 5, 6, 9), (free, held, stuck, 1, 1, 4),
            (free, held, stuck, 1, 1, 2))


def bill(old, new, faster, slower):
    sides = []
    for i, (before, after) in enumerate(zip(reference_counts(*old), reference_counts(*new))):
        def details(row):
            a, b, c, x, y, z = row
            return a*x+b*y+c*z, (z if c else y if b else x), c
        base, peak, late = details(before)
        total, worst, count = details(after)
        sides.append(dict(jobs=sum(new), total=total, saved=base-total, worst_sum=worst,
                          worst_change=worst-peak, late=count, late_change=count-late,
                          faster=faster[i], slower=slower[i]))
    return sides


def collect(parts):
    totals = [Counter(), Counter(), Counter()]
    peaks = [Counter(), Counter(), Counter()]
    grades = Counter()
    for score, weight in parts:
        for i, side in enumerate(score):
            totals[i].update({k: n*weight for k, n in side.items()})
            peaks[i][str(side["worst_sum"])] += weight
        grades["harm" if any(s["slower"] for s in score) else
               ("gain" if score[0]["saved"] > 0 else "flat")] += weight
    return dict(sides=totals, peak=peaks, rating=grades)


def budget(count, field):
    parts = []
    for (g, h), times in count.items():
        if field == "work":
            old, new = (0, 0, 13), (g, h, 13-g-h)
        else:
            old = (1, 1, 24) if field == "including_source" else (3, 6, 17)
            new = (3+g, 6+h, 17-g-h)
            if field == "including_source":
                g += 2
                h += 5
        parts.append((bill(old, new, (g, 0, 0), (h,)*3), times))
    return collect(parts)


def first(mask):
    return str((mask & -mask).bit_length()) if mask else "-"


def segments(mask):
    # Count from bit boundaries and a centered three-position window.
    ends = mask & ~(mask >> 1)
    starts = mask & ~(mask << 1)
    single = starts & ends & 4094
    again = mask & (mask >> 6)
    together = mask
    for s in range(1, 7):
        together &= mask >> s
    reopened = again & ~together
    return dict(runs=starts.bit_count(), multiple=(starts & ~ends).bit_count(),
                single=single.bit_count(), left=mask & 1, right=mask >> 12,
                returned=ends.bit_count()-(mask >> 12), again=reopened.bit_count(),
                again_sites=int(reopened != 0), single_again=(reopened & single & (single >> 6)).bit_count())


segments = lru_cache(maxsize=8192)(segments)


def summarize(ledger):
    events, states, starts, known, runs = (Counter() for _ in range(5))
    instant, harms = [0]*13, [0]*13
    payments = Counter()
    for (truth, mask, signal), n in ledger.items():
        g = (truth & mask).bit_count()
        h = (mask & ~truth).bit_count()
        payments[g, h] += n
        for k, v in dict(sites=1, jobs=13, gain=g, harm=h, skipped=truth.bit_count()-g,
                         possible=truth.bit_count(), no_opportunity=truth == 0,
                         idle=mask == 0, hurt_sites=h > 0, exact=mask == truth).items():
            events[k] += v*n
        for k, v in segments(mask).items():
            runs[k] += v*n
        for k in signal:
            states[k] += n
        starts[first(mask)] += n
        known[first(indicator(k in ("fast", "slow") for k in signal))] += n
        for j in range(13):
            instant[j] += (mask >> j & 1)*n
            harms[j] += ((mask & ~truth) >> j & 1)*n
    return dict(events=events, statuses=states, starts=starts, known=known, spans=runs,
                instant=instant, harms=harms, **{f: budget(payments, f)
                                               for f in ("work", "whole", "including_source")})


def correspondence(book, counts, fire, mult):
    unique = indicator(n == "1" for n in counts)
    book["first_unique"][first(unique)] += mult
    for i, c in enumerate(counts):
        book["remaining"][i][c] += mult
    book["counts"].update(dict(nonunique_end=mult*(not unique), prior=mult*(fire & ~unique).bit_count(),
                               prior_sites=mult*bool(fire & ~unique), acted_without_unique=mult*bool(fire and not unique)))


def changed(book, row, alt, truth, different, amount):
    mask, s = row
    other, t = alt
    xor = mask ^ other
    dg = (truth & other).bit_count()-(truth & mask).bit_count()
    dh = (other & ~truth).bit_count()-(mask & ~truth).bit_count()
    d = dict(sites=1, input=different, action_sites=xor != 0, action=xor.bit_count(),
             reason=sum(a != b for a, b in zip(s, t)), missed_now=(mask & xor).bit_count(),
             added_now=(other & xor).bit_count(), A=dg-3*dh, B=-3*dh, C=-dh)
    for k, value in d.items():
        book["counts"][k] += value*amount
    book["first"][first(xor)] += amount


def rebuild(split):
    all_codes = cycles(split)
    sites = len(all_codes)*72
    rows = []
    ledger = {k: Counter() for k in METHODS}
    edits = {k: dict(counts=Counter(), first=Counter()) for k in ("mask", "swap", "reverse")}
    align = dict(first_unique=Counter(), counts=Counter(), remaining=[Counter() for _ in range(13)])
    for code in all_codes:
        cycle = [SYMBOLS[int(x)] for x in code]
        for offset in range(6):
            truth, counts, now, signals, diff = execute(cycle, offset)
            for wiring in permutations("012"):
                p = "".join(wiring)
                arms = fill(p, signals, now)
                correspondence(align, counts, arms["rank"][0], 2)
                for name in edits:
                    changed(edits[name], arms["rank"], arms[name], truth, name != "swap" or diff, 2)
                for unit in (3, 5):
                    arms["raw"] = arms["position"] if unit == 3 else (0, ("unseen",)*13)
                    for name, (mask, trace) in arms.items():
                        ledger[name][truth, mask, trace] += 1
                    rows.append([code, str(offset), p, str(unit), str(truth), counts,
                                 *(str(arms[k][0]) for k in METHODS)])
    change = {k: sites//2 if k == "raw" else 0 for k in METHODS}
    source = bill((0, 0, 7), (2, 5, 0), (2, 0, 0), (5,)*3)
    old = bill((1, 5, 0), (1, 1, 4), (4,)*3, (0,)*3)
    summary = dict(sites=sites, split=split, cycles=len(all_codes), changed_clock=change,
                   changes=edits, alignment=align, acquisition=collect([(source, sites)]),
                   warm=collect([(old, sites)]), methods={k: summarize(v) for k, v in ledger.items()})
    return bare(summary), rows


def check_split(split):
    summary, rows = rebuild(split)
    with (ROOT/(split+".csv")).open(encoding="ascii", newline="") as f:
        head, *body = csv.reader(f)
    expect(head, ["cycle", "offset", "ports", "unit", "benefit", "maps", *METHODS], "columns")
    return dict(scalars=expect(load(split+".json"), summary, split), rows=len(body),
                cells=expect(body, rows, "rows"))


if __name__ == "__main__":
    print(check_split(sys.argv[1]))
