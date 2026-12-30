"""Independent checks using counts of past visits. No imports from the experiment."""

from csv import reader
from functools import cache
from itertools import product
import json
from pathlib import Path
from zlib import crc32


HERE = Path(__file__).resolve().parent
INITIAL = {6: (0, 1, 3, 2), 7: (2, 0, 1, 3), 8: (1, 3, 0, 1)}
LABELS = {6: ("single", "diff", "reply"),
          7: ("single", "diff", "signed", "support", "reply"),
          8: ("instant", "once", "twice", "diverse", "next", "previous", "reply")}
TYPES = ("quiet", "physical", "meter", "arrival", "hidden")
LAST = ("quiet", "physical", "meter", "stuck")


def load(name):
    with (HERE / name).open(encoding="utf-8", newline="") as handle:
        rows = list(reader(handle))
    return rows[1:]


def check(ok, reason):
    if not ok:
        raise ArithmeticError(reason)


@cache
def encoded(view):
    # In sorted channel order only positions two, three and four are changed.
    return view[:2] + view[2:5].translate(str.maketrans("01", "10")) + view[5:]


@cache
def display(world, start, counts, affected=-1, before=0):
    """Direct formula. The left pan cycles down modulo total mass plus one."""
    clock = (start[3] + sum(counts)) % 4
    if world == "wheel":
        a, b, c = [(start[i] + used) % 4 for i, used in enumerate(counts)]
        digits = ((b + (affected == 1)) % 4, clock, c, b,
                  (a + (affected == 0)) % 4, a, (c + (affected == 2)) % 4)
    else:
        positions = []
        for i, used in enumerate(counts):
            if affected == i:
                at_cut = (start[i] - before) % 4
                x = (max(0, at_cut - 1) - (used - before)) % 3
                positions.append((x, 2 - x))
            else:
                x = (start[i] - used) % 4
                positions.append((x, 3 - x))
        (a, ra), (b, rb), (c, rc) = positions
        digits = (clock, ra, rc, a, b, c, rb)
    return "".join(map(str, digits))


def certify_archive():
    rows = []
    old = {"pan": "345", "wheel": "023"}
    for kind in ("wheel", "pan"):
        for state in product(range(4), repeat=4):
            start = display(kind, state, (0, 0, 0))
            for k, q in enumerate("abc"):
                after = display(kind, state, tuple(int(i == k) for i in range(3)))
                rows.append([kind, start, q, old[kind][k], after])
    check(rows == load("catalog.csv"), "historical readings differ")
    basic = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))
    extra = json.loads((HERE / "extended.json").read_text(encoding="utf-8"))
    for kind, pairs, common in (("wheel", ("MS", "AH", "GT"), "B"),
                                ("pan", ("BH", "MT", "GS"), "A")):
        for tag in ("plain", "coded"):
            rule = extra[tag][kind]
            if tag == "plain":
                check(basic[kind] == {k: v for k, v in rule.items() if k != "relations"},
                      "basic rules differ")
            check(rule["answers"] == dict(zip("abc", old[kind])), "old answer differs")
            check(rule["changed_by"][common] == list("abc"), "shared channel differs")
            check(len(rule["relations"]) == 3, "unexpected pair count")
            for q, pair in zip("abc", pairs):
                for key in pair:
                    check(rule["changed_by"][key] == [q], "wrong local assignment")
                match, = [r for r in rule["relations"] if "".join(r["keys"]) == pair]
                eq = [[-1, 0]] if kind == "wheel" else [[1, 3]]
                check(match["equations"] == (eq if tag == "plain" else []), "sign mismatch")
                possible = set()
                for x in range(4):
                    y = x if kind == "wheel" else 3 - x
                    values = [1 - v if tag == "coded" and k in "GHM" and v <= 1 else v
                              for k, v in zip(pair, (x, y))]
                    possible.add(tuple(values))
                check(match["seen"] == [list(p) for p in sorted(possible)], "joint support")
    return len(rows)


def plans(n):
    for letters in product("abc", repeat=n if n < 8 else 6):
        word = ("ca" if n == 8 else "") + "".join(letters)
        for site in "abc":
            for cut in {6: (2, 4), 7: (3,), 8: (2,)}[n]:
                yield word, site, cut


def base_case(world, word, site, cut):
    n = len(word)
    normal, shifted = [], []
    previous = word[:cut].count(site)
    for t in range(n + 1):
        visits = tuple(word[:t].count(q) for q in "abc")
        line = display(world, INITIAL[n], visits)
        normal.append(line)
        shifted.append(line if t < cut else
                       display(world, INITIAL[n], visits, "abc".index(site), previous))
    answers = "023" if world == "wheel" else "345"
    proposed = word.translate(str.maketrans("abc", answers))
    changed = "130" if world == "wheel" else "234"
    actual = "".join(changed["abc".index(site)] if i >= cut and q == site else proposed[i]
                     for i, q in enumerate(word))
    return normal, shifted, proposed, actual


def calculated_flags(n, world, coded, word, site, cut, mode, first, t, view, anomalous):
    """Compute a single decision directly from the prefix and physical case."""
    j = "abc".index(site)
    bit = str(1 << j)
    zero = "0"
    wrong = t >= first and mode in ("physical", "arrival", "hidden")
    if n == 8:
        if wrong:
            return bit * 7
        if not anomalous or t >= first:
            return zero * 7
        other = word[cut:t]
        tests = (True, bool(other), len(other) >= 2, len(set(other)) == 2,
                 "abc"[(j + 1) % 3] in other, "abc"[j - 1] in other, False)
        return "".join(bit if ok else zero for ok in tests)
    difference = anomalous and world == "wheel"
    if coded and difference:
        a, b = ((4, 5), (0, 3), (2, 6))[j]
        difference = abs(int(view[a]) - int(view[b])) > 1
    line = zero + (bit if difference else zero)
    if n == 7:
        line += (bit if anomalous and not coded else zero) + (bit if anomalous else zero)
    return line + (bit if wrong else zero)


def check_events(events, seq, state, world, coded, mode, wire, expected, raw=None):
    """Recompute every recorded pre-decision, reveal and receipt field."""
    word, site, cut = seq
    normal, shifted, proposed, damaged = state
    n = len(word)
    first = word.find(site, cut) + 1 or n + 1
    working = mode in ("physical", "arrival", "hidden")
    result = damaged if working else proposed
    begin = first if mode == "arrival" else n + 1 if mode in ("quiet", "hidden") else cut
    stop = n + 1
    if n == 8 and mode == "meter":
        contact = "abc"[("abc".index(site) + wire) % 3]
        stop = word.find(contact, cut) + 1 or n + 1
    closing = []
    masks = []
    edit = "-"
    for t in range(n + 1):
        bad = begin <= t < stop
        view = shifted[t] if bad else normal[t]
        if coded:
            view = encoded(view)
        flags = calculated_flags(n, world, coded, word, site, cut, mode, first, t, view, bad)
        if t == 0:
            events[0].append(view + flags)
        else:
            if mode == "arrival" and t == first:
                opening = encoded(shifted[t-1]) if coded else shifted[t-1]
                live = calculated_flags(n, world, coded, word, site, cut, mode, first,
                                        t - 1, opening, True)
                edit = str(t) + opening
            else:
                opening = closing[-1]
                live = masks[-1]
            events[2 * t - 1].append(word[t-1] + opening + proposed[t-1] + live)
            events[2 * t].append(result[t-1] + view + flags)
            masks.append(live)
        closing.append(view)
        masks.append(flags)
    series = ["".join(axis) for axis in zip(*masks, strict=True)]
    check(series == expected, f"independent decision differs in {world} {n} {mode}")
    if raw is not None:
        check(raw == [word, site, str(cut), mode, "/".join(closing), edit, proposed,
                      result, *series], "six-step log differs")
    return result


def all_traces(n, score):
    """The callback receives verified series to audit all published scores."""
    clock_name = {6: "seals.csv", 7: "seven_marks.csv", 8: "eight_marks.csv"}[n]
    calendar = {}
    for fields in load(clock_name):
        key = tuple(fields[:-4])
        index, phase, count, digest = fields[-4:]
        check(phase == ("start" if index == "0" else "ask" if int(index) % 2 else "see"),
              "acknowledgement phase")
        batch = calendar.setdefault(key, [])
        check(len(batch) == int(index), "receipt index differs")
        batch.append((int(count), digest))
    patterns = {}
    if n != 6:
        for number, *series in load("patterns.csv" if n == 7 else "variety_patterns.csv"):
            check(number == str(len(patterns)), "pattern numbers")
            patterns[number] = series
    visited = set()
    total = 0
    stamps = 0
    for world in ("pan", "wheel"):
        prefix = {6: "", 7: "seven_", 8: "eight_"}[n]
        raw = load(prefix + world + ".csv")
        modes = LAST if n == 8 else TYPES
        cases = list(plans(n))
        circuits = (-1, 1) if n == 8 else (0,)
        codes = (False, True) if n == 7 else (n == 8,)
        check(len(raw) == len(cases) * (len(modes) if n == 6 else len(circuits)), "sample count")
        for coded in codes:
            label = world + ("_coded" if coded else "_plain") if n == 7 else world
            for k, wire in enumerate(circuits):
                batches = {mode: [[] for _ in range(2 * n + 1)] for mode in modes}
                for offset, seq in enumerate(cases):
                    word, site, cut = seq
                    state = base_case(world, word, site, cut)
                    normal, shifted, old, damaged = state
                    if n > 6:
                        log = raw[offset * len(circuits) + k]
                        transform = encoded if n == 8 else str
                        head = [word, site, str(wire or cut), "/".join(map(transform, normal)),
                                "/".join(map(transform, shifted)), old, damaged]
                        check(log[:7] == head, "base state or outcome differs")
                    for m, mode in enumerate(modes):
                        if n == 6:
                            single = raw[m * len(cases) + offset]
                            series = single[8:]
                        else:
                            single = None
                            index = log[7 + m + (len(modes) if n == 7 and coded else 0)]
                            visited.add(index)
                            series = patterns[index]
                        result = check_events(batches[mode], seq, state, world, coded, mode,
                                              wire, series, single)
                        score(label, mode, wire, seq, old, result, series)
                        total += 1
                for mode, events in batches.items():
                    key = (label, mode, str(wire)) if n == 8 else (label, mode)
                    receipts = calendar.pop(key)
                    for lines, (quantity, code) in zip(events, receipts, strict=True):
                        check(len(lines) == quantity and
                              crc32("/".join(lines).encode("ascii")) == int(code, 16),
                              "independent acknowledgement mismatch")
                        stamps += 1
    check(not calendar and set(patterns) == visited, "unaccounted data")
    return total, stamps
