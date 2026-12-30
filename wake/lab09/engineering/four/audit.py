"""Independent audit. Uses only the published records, the design and stdlib.

Match jobs to free slots, solve hypotheses by the arrival of counterexamples,
reassemble every ledger entry, and recount outcomes from sets of query dates.
No simulator, reader or scoring implementation is imported.
"""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

DAYS = tuple(range(1, 25))
SHIFTS = (-1, 0, 1)
NEVER = 99
LOADS = [n for n in range(16) if bin(n).count("1") % 2 == 0]
GATES = ("A", "B", "and", "or", "M", "twinA", "twinB")
PROFILES = ("now", "one", "three", "jitter", "holes", "noY")
CLOCKS = ((0, 0, 0, 0), (-1, 1, 0, -1), (1, -1, 0, -1))
CODES = "0123456789ABCDEFGHIJKLMNOPQRSTUV"
PANEL = ("dense", "p0", "p1", "p2", "p3")
ACTIONS = ("local", "four", "single", "open", "calibrated", "literal", "known",
           "backfill", "last", "most")
NAMES = ("runs clean dirty target hit wrong double neither mixed conflict matched2 "
         "zero lead by_U both_free unsplit split_late ever_pick ever_wrong retracted "
         "queries unanswered original_errors held cost kept saved missed clean_cost").split()
WHY = ("no_divergence not_yet no_external no_marker omitted late clock unresolved hit").split()


def read(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as stream:
        return list(DictReader(stream))


def objects(name):
    return json.loads(Path(name+".json").read_text(encoding="ascii"))


def word(instants):
    return "".join("1" if t in instants else "0" for t in DAYS)


def physical(stage, kind):
    orders, starts = {
        "dev": ((1, 4, 7, 10, 13, 16, 19, 22), (4, 9, 14, 19)),
        "test": ((1, 4, 6, 9, 13, 15, 18, 22, 24), (3, 8, 12, 17)),
    }[stage]
    line = {}
    all_days = set(DAYS)
    for code in LOADS:
        busy = {v for i, s in enumerate(starts) if (code >> i) % 2 for v in (s, s+1)}
        if kind == "queue":
            # Match in arrival order. No mutable queue.
            free = all_days-busy
            delivered = set()
            for order in orders:
                slots = {x for x in free if x >= order}
                if slots:
                    delivered.add(min(slots))
                    free.remove(min(slots))
        else:
            delivered = set(orders)-{d+n for d in busy for n in (1, 2)}
        line[code] = delivered
    m = set(orders)
    for i, (left, right, gate) in enumerate(product(LOADS, LOADS, GATES)):
        a, b = line[left], line[right]
        y = {"A": a, "B": b, "M": m, "and": a & b, "or": a | b,
             "twinA": a, "twinB": b}[gate]
        ea, eb = {
            "A": (all_days, set()), "B": (set(), all_days), "and": (b, a),
            "or": (all_days-b, all_days-a)
        }.get(gate, (set(), set()))
        assert a and b and a != all_days and b != all_days
        yield dict(world=str(i), left=str(left), right=str(right), gate=gate,
                   A=word(a), B=word(b), M=word(m), Y=word(y),
                   effectA=word(ea), effectB=word(eb),
                   F=str(min(a ^ b, default=0)), U=str(min(m ^ y, default=0)))


@lru_cache(maxsize=8192)
def stream(bits, col, offset, profile):
    """All sent rows, including those received beyond the observation horizon."""
    arrivals = []
    lag_cycle = ((0, 1, 2, 3), (0, 1, 2, 3), (1, 2, 3, 0), (2, 3, 0, 1))[col]
    for t, bit in enumerate(map(int, "000"+bits), -2):
        if profile == "holes" and t % 4 == 1:
            continue
        if profile == "noY" and col == 3:
            continue
        lag = {"one": 1, "now": 0, "three": 3, "noY": 0}.get(profile, lag_cycle[t % 4])
        if t+lag >= 1:
            arrivals.append((t, col, t+offset, bit, t+lag))
    return tuple(arrivals)


@lru_cache(maxsize=16384)
def models(rows, style):
    """For each guess: records on its proposed timeline and first invalid lag."""
    choices = SHIFTS if style == "local" else (0,)
    out = {}
    for d in choices:
        invalid = NEVER
        index = {}
        for t, col, stamp, value, seen in rows:
            when = stamp-d if style in ("local", "literal") else t
            if style == "local" and seen-when not in range(4):
                invalid = min(invalid, seen)
            available = t if style == "backfill" else seen
            assert when not in index
            index[when] = (value, available)
        out[d] = (invalid, index)
    return out


@lru_cache(maxsize=65536)
def deadline(inputs, yrows, style, logic):
    """Max over clock guesses of first contradictory receipt, including lags.

    With AND, Y=1 is contradicted by either known zero. Y=0 needs two
    known ones for a contradiction. OR is the bit-complement dual.
    """
    best = -NEVER
    alternatives = [models(chan, style).values() for chan in (*inputs, yrows)]
    for clocks in product(*alternatives):
        failure = min(c[0] for c in clocks)
        if failure <= best:
            continue
        for t, (y, seen) in clocks[-1][1].items():
            if seen >= failure:
                continue
            if len(inputs) == 1:
                item = clocks[0][1].get(t)
                if item and item[0] != y:
                    failure = min(failure, max(seen, item[1]))
            else:
                x1, x2 = clocks[0][1].get(t), clocks[1][1].get(t)
                if y == (logic == "and"):
                    for x in (x1, x2):
                        if x and x[0] != y:
                            failure = min(failure, max(seen, x[1]))
                elif x1 and x2 and x1[0] == x2[0] != y:
                    failure = min(failure, max(seen, x1[1], x2[1]))
            if failure <= best:
                break
        best = max(best, failure)
        if best == NEVER:
            break
    return best


def candidates(channels, style):
    a, b, m, y = channels
    expiry = [deadline(xs, y, style, logic)
              for xs, logic in (((a,), "copy"), ((b,), "copy"), ((a, b), "and"),
                                ((a, b), "or"), ((m,), "copy"))]
    return "".join(CODES[sum(2**i for i, stop in enumerate(expiry) if stop >= r)]
                   for r in DAYS)


def domains(channels):
    return "".join(str(sum(2**(1+d) for d, (stop, _) in models(rows, "local").items()
                           if stop >= r)) for r in DAYS for rows in channels)


@lru_cache(maxsize=8192)
def positives(rows):
    hits = [a[-1] for a in rows if a[-2]]
    return [(max(arrived, default=0), len(arrived))
            for r in DAYS for arrived in [[s for s in hits if s < r]]]


def basic(channels, i):
    return "".join(str(1+(a[i] <= b[i])+(a[i] == b[i]))
                   for a, b in zip(*map(positives, channels[:2]), strict=True))


def observe(world, profile, offset):
    return tuple(stream(world[key], col, CLOCKS[offset][col], profile)
                 for col, key in enumerate("ABMY"))


def receipts(mark, channels):
    for style in ("local", "known", "literal", "backfill"):
        actual = candidates(channels, style)
        assert actual == mark[style], (mark["slot"], style, actual, mark[style])
    assert domains(channels) == mark["clocks"]
    assert basic(channels, 0) == mark["last"]
    assert basic(channels, 1) == mark["most"]


def exchange(worlds, marks):
    mirror = {"A": "B", "B": "A", "twinA": "twinB", "twinB": "twinA"}
    index = {(w["left"], w["right"], w["gate"]): int(w["world"]) for w in worlds}
    swap = str.maketrans(CODES, "".join(CODES[i//4*4+(0, 2, 1, 3)[i % 4]]
                                      for i in range(32)))
    pairs = twins = 0
    for mark in marks:
        w = worlds[int(mark["world"])]
        g, o, pos = w["gate"], int(mark["offset"]), PROFILES.index(mark["profile"])
        other = index[w["right"], w["left"], mirror.get(g, g)]
        alt = marks[18*other+6*(0, 2, 1)[o]+pos]
        for key in ("local", "known", "literal", "backfill", "last", "most"):
            assert mark[key].translate(swap) == alt[key]
        clock = mark["clocks"]
        assert "".join(clock[i+1]+clock[i]+clock[i+2:i+4]
                       for i in range(0, 96, 4)) == alt["clocks"]
        pairs += 1
        if g in ("A", "B"):
            dupe = index[w["left"], w["right"], "twin"+g]
            copy = marks[18*dupe+6*o+pos]
            assert w["Y"] == worlds[dupe]["Y"]
            assert all(mark[k] == copy[k] for k in mark if k not in ("slot", "world"))
            assert worlds[dupe]["effect"+g] == "0"*24 and w["effect"+g] == "1"*24
            twins += 1
    assert pairs == 8064 and twins == 2304


def ledger(path, table, worlds, marks):
    # Rebuild packets from design, ignoring the simulator's send queue.
    rows = iter(read(path+"_log"))
    digest = bytes(32)

    def check(t, kind, *args):
        nonlocal digest
        raw = json.dumps((t, kind, args), sort_keys=True, separators=(",", ":")).encode("ascii")
        digest = sha256(digest+raw).digest()
        assert next(rows) == dict(round=str(t), phase=kind, bytes=str(len(raw)),
                                  digest=digest.hex())

    check(0, "freeze", table, len(marks))
    packets = [[] for r in DAYS]
    for idx, (w, off, profile) in enumerate(product(worlds, range(3), PROFILES)):
        mark = marks[idx]
        assert (mark["slot"], mark["world"], mark["offset"], mark["profile"]) == (
            str(idx), w["world"], str(off), profile)
        channels = observe(w, profile, off)
        receipts(mark, channels)
        batch = [[] for r in DAYS]
        for _, col, tag, bit, seen in sorted(x for group in channels for x in group):
            if seen < 24:
                batch[seen].append((col, tag+100, bit))
        for i, group in enumerate(batch):
            packets[i].append(group)
    for i, batch in enumerate(packets):
        decisions = []
        true_clock = []
        for row in marks:
            packed = int(row["clocks"][4*i:4*i+4][::-1], 8)
            decisions.append([CODES.index(row["local"][i]), CODES.index(row["literal"][i]),
                              packed, int(row["last"][i]), int(row["most"][i])])
            true_clock.append(CODES.index(row["known"][i]))
        check(i+1, "before", dict(before=i+1, batches=batch), decisions, true_clock)
        check(i+1, "reveal", (i+1) % 4, [[int(w[k][i]) for k in "ABMY"] for w in worlds])
        packets[i] = None
    assert next(rows, None) is None


def action(mask, method):
    effects = {k for i, k in enumerate("ABDDN") if mask & 2**i}
    if method == "single":
        effects &= {"A", "B"}
    if method == "four":
        effects.discard("N")
    if method == "open" and effects.intersection({"A", "B"}):
        effects.add("N")
    if len(effects) > 1:
        return "?"
    return next(iter(effects), "C")


TRANSLATE = {m: str.maketrans(CODES, "".join(action(i, m) for i in range(32)))
             for m in ACTIONS}


def reports(mark):
    values = {m: mark[m if m in mark else "local"].translate(TRANSLATE[m]) for m in ACTIONS}
    values["calibrated"] = "".join(label if set(mark["clocks"][4*i:4*i+4]) <= set("124")
                                    else "?" for i, label in enumerate(values["local"]))
    return values


@lru_cache(maxsize=65536)
def activity(seq, target):
    picks = {i for i, letter in enumerate(seq, 1) if letter in ("A", "B")}
    ok = {i for i in picks if seq[i-1] == target}
    start = min(picks, default=0)
    name = seq[start-1] if start else "-"
    first_bad = min(picks-ok, default=0)
    drop = next((t for t, letter in enumerate(seq, 1)
                 if start and t > start and letter != name), 0)
    return f"{start}.{name}.{first_bad}.{drop}", picks, ok, drop


def onset(seq, t):
    return 1+max((i for i, x in enumerate(seq[:t], 1) if x != seq[t-1]), default=0)


def unbound(mark, start):
    return all(int(d).bit_count() > 1 for d in mark["clocks"][4*start-4:4*start-2])


def costs(seq, errors, target, cuts, f, mark, detail):
    _, picks, ok, drop = detail
    counts = Counter()
    count = len(cuts)
    noisy = set(cuts)-{0}
    counts.update(dict(
        runs=count, dirty=len(noisy), clean=count-len(noisy), queries=24,
        target=len(noisy)*int(target in ("A", "B")),
        unsplit=len(noisy)*int(not f), split_late=sum(t <= f for t in noisy),
        original_errors=len(errors), held=len(picks), cost=len(picks-errors),
        saved=len(errors & ok), missed=len(errors-ok), kept=24-len(errors | picks),
        ever_pick=count*bool(picks), ever_wrong=count*bool(picks-ok), retracted=count*bool(drop),
        matched2=len(noisy & picks)*int(target in ("A", "B")),
        hit=len(noisy & ok), wrong=len(noisy & (picks-ok)),
    ))
    if not errors:
        counts["clean_cost"] = len(picks)
    elif count == 4:
        counts["clean_cost"] = sum(not cuts[i % 4] for i in picks)
    for t in noisy-picks:
        counts[{"?": "mixed", "C": "conflict", "D": "double", "N": "neither"}[seq[t-1]]] += 1
    for t in noisy & ok:
        first = onset(seq, t)
        counts["zero"] += (first == t)
        counts["lead"] += t-first
        counts["by_U"] += (first <= min(errors))
        counts["both_free"] += unbound(mark, first)
    return counts


def diagnosis(book, reasons, row, w, full, target, choice, v, t):
    if not t:
        return
    i = t-1
    f, u = int(w["F"]), int(w["U"])
    act = {m: sequence[i] for m, sequence in choice.items()}
    start = onset(choice["local"], t) if act["local"] in ("A", "B") else 0
    event = dict(slot=int(row["slot"]), world=int(w["world"]), gate=w["gate"],
                 offset=int(row["offset"]), profile=row["profile"], effect=target,
                 view=v-1 if v else "dense", F=f, U=u, T=t, states=act,
                 local_candidates=row["local"][i], local_start=start)
    if w["gate"].startswith("twin") and start:
        book.setdefault("misleading_twin", event)
    if target not in ("A", "B"):
        return
    if not v and act["four"] == target:
        book.setdefault("earlier_without_common_input", event)
    if act["literal"] in ("A", "B") and act["literal"] != target:
        book.setdefault("false_alignment", event)
    label = next(label for label, holds in (
        ("hit", act["local"] == target), ("no_divergence", not f), ("not_yet", t <= f),
        ("no_external", row["profile"] == "noY"), ("no_marker", t <= u),
        ("clock", act["known"] == target), ("late", act["backfill"] == target),
        ("omitted", full[i] == target), ("unresolved", True)) if holds)
    reasons["sparse" if v else "dense"][label] += 1
    if label == "hit":
        if t > start:
            book.setdefault("sparse_advance", event)
        if unbound(row, start):
            book.setdefault("uncalibrated", event)
    if label == "clock":
        book.setdefault("clock_ambiguity", event)
    if label == "late":
        book.setdefault("backfill_only", event)


def count(stage, kind, worlds, marks, scores, details, reasons):
    onsets = read(stage+"_"+kind+"_onsets")
    book = {}
    assert len(onsets) == len(marks)
    for mark, row in zip(marks, onsets, strict=True):
        w = worlds[int(mark["world"])]
        target = {"00": "N", "10": "A", "01": "B", "11": "D"}[
            max(w["effectA"])+max(w["effectB"])]
        errors = {r for r in DAYS if w["Y"][r-1] != w["M"][r-1]}
        times = [int(w["U"])]+[min({t for t in errors if t % 4 == j}, default=0)
                               for j in range(4)]
        choice = reports(mark)
        assert (mark["slot"], target) == (row["slot"], row["target"])
        assert times == [int(row[k]) for k in PANEL]
        for method, seq in choice.items():
            facts = activity(seq, target)
            assert row[method] == facts[0]
            for view, cuts in [("dense", times[:1]), ("sparse", times[1:])]:
                c = costs(seq, errors, target, cuts, int(w["F"]), mark, facts)
                key = kind, view, w["gate"]
                scores[(*key, method)].update(c)
                if method == "local":
                    details[(*key, mark["profile"], mark["offset"])].update(c)
        full = marks[18*int(mark["world"])]["known"].translate(TRANSLATE["known"])
        for v, t in enumerate(times):
            diagnosis(book, reasons[kind], mark, w, full, target, choice, v, t)
    assert objects(stage+"_examples")[kind] == book


def compare(table, counters, keys, metrics):
    data = read(table)
    assert len(data) == len(counters)
    for row, (key, values) in zip(data, sorted(counters.items()), strict=True):
        assert tuple(row.pop(name) for name in keys.split()) == key
        want = {name: str(values[name]) for name in metrics}
        assert row == want, (table, key, row, want)


def run(stage):
    if not __debug__:
        raise RuntimeError("enable assertions")
    scores, details = defaultdict(Counter), defaultdict(Counter)
    reasons = {k: defaultdict(Counter) for k in ("queue", "cool")}
    table = [[[int(m), int(m)] for m in "010110001101"], [0, 1]]
    assert objects(stage+"_old") == {"queue": table, "cool": table}
    for kind in ("queue", "cool"):
        path = stage+"_"+kind
        worlds = list(physical(stage, kind))
        assert worlds == read(path+"_work") and len(worlds) == 448
        marks = read(path+"_marks")
        ledger(path, table, worlds, marks)
        exchange(worlds, marks)
        count(stage, kind, worlds, marks, scores, details, reasons)
    compare(stage+"_scores", scores, "machine view gate method", NAMES)
    compare(stage+"_clocks", details, "machine view gate profile offset", NAMES)
    why = {(k, p): v for k, views in reasons.items() for p, v in views.items()}
    compare(stage+"_reasons", why, "machine view", WHY)
    for func in (activity, deadline, models, positives, stream):
        func.cache_clear()


if __name__ == "__main__":
    import sys
    run(sys.argv[1])
    print("independent arrival and scoring audit passed", sys.argv[1])
