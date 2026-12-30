"""Independent audit from serial finish times, direct gates and receipt calendars."""

import csv
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

GATES = ("X", "Y", "join", "first", "twin")
BASIC = ("match", "recent", "most")
TRANSFER = BASIC + ("cover", "demand")


def rows(name):
    with open(name + ".csv", newline="", encoding="ascii") as f:
        yield from csv.DictReader(f)


def eq(got, expected, label):
    if got != expected:
        raise ValueError((label, got, expected))


def exact(row, expected, context):
    eq(row, {k: str(v) for k, v in expected.items()}, context)


def digit(t):
    return "-" if t is None else str(t)


def serial(word, side):
    # Closed form. The last uninterrupted suffix with the largest finish wins.
    durations = {"f": (1, 1), "h": (2, 2), "u": (2, 1), "v": (1, 2)}
    cumulative = 0
    offset = 0
    answer = []
    for t, token in enumerate(word):
        if token == ".":
            answer.append(None)
            continue
        offset = max(offset, t - cumulative)
        cumulative += durations[token][side]
        answer.append(offset + cumulative - 1)
    return answer


def dates(seq):
    return "".join("-" if t is None else "0123456789abcdef"[t] for t in seq)


def gate_result(x, y, gate):
    output = []
    cx = []
    cy = []
    masks = []
    for u, v in zip(x, y, strict=True):
        if u is None:
            a = l = r = None
            active = 0
        elif gate == "X":
            a, l, r, active = u, None, u, 1
        elif gate == "Y":
            a, l, r, active = v, v, None, 2
        elif gate == "join":
            a, l, r, active = max(u, v), None, None, 3
        elif gate == "first":
            a, l, r = min(u, v), v, u
            active = 1 if u < v else (2 if v < u else 0)
        elif gate == "twin":
            a, l, r, active = u, u, u, 0
        else:
            raise ValueError(gate)
        output.append(a)
        cx.append(l)
        cy.append(r)
        masks.append(active)
    return output, cx, cy, masks


def occupancy(seq, ticks):
    return "".join(str(seq.count(t)) for t in range(ticks))


def returning(out, kind):
    if kind == "slide":
        return "0" + out[:-1]
    return "".join(str(out[j-2:j+1].count("1")) if j % 3 == 2 else "0" for j in range(len(out)))


def check_training():
    frozen = json.loads(Path("frozen.json").read_bytes())
    history = rows("old")
    for kind in ("slide", "cart"):
        candidates = [(1, 0, i) for i in range(3)] + [(p, j, 0) for p in (2, 3) for j in range(p)]
        deadlines, pressure, debt = [], [], []
        for chars in product(".fh", repeat=5):
            if chars.count("h") > 2:
                continue
            orders = "".join("0" if c == "." else "1" for c in chars) + "00000"
            completed = serial(chars, 0)
            out = occupancy(completed, 10)
            releases = returning(out, kind)
            exact(next(history), dict(site=kind, requests=orders, output=out, a=releases, b=releases),
                  "synchronous work")
            for i, t in enumerate(completed):
                if t is not None:
                    deadlines.append(t-i)
                    pressure.append(orders[:i].count("1") - sum(map(int, releases[:i])))
                    debt.append(orders[:i].count("1") - out[:i].count("1"))
            for period, phase, lag in candidates.copy():
                for now, actual in enumerate(releases):
                    due = now - lag
                    val = 0
                    if due >= 0 and due % period == phase:
                        val = out[max(0, due-period+1):due+1].count("1")
                    if val != int(actual):
                        candidates.remove((period, phase, lag))
                        break
        eq(frozen[kind], dict(deadline=max(deadlines), pressure=max(pressure),
                             rules=[list(r) for r in candidates]), kind)
        eq([debt.count(i) for i in range(3)], [433, 161, 6], "public backlog")
        eq((max(deadlines), max(pressure), max(debt)), (2, 3, 2), "old limits")
    eq(next(history, None), None, "extra training rows")
    print("independent old schedules, deadlines and instruments", 384, flush=True)


def inputs(n):
    for a in product(".huv", repeat=n):
        if n == 6 or set(a) <= set(".h") or all(a.count(c) == 2 for c in ".huv"):
            yield "".join(a)


def cases(stage):
    n = 6 if stage == "dev" else 8
    idx = 0
    existing = rows(stage + "_work")
    for word in inputs(n):
        x, y = serial(word, 0), serial(word, 1)
        for gate in GATES:
            output, l, r, masks = gate_result(x, y, gate)
            exact(next(existing), dict(case=idx, word=word, gate=gate, x=dates(x), y=dates(y),
                                      outside=dates(output), cut_x=dates(l), cut_y=dates(r),
                                      cause="".join(map(str, masks))), "interventions")
            yield idx, word, gate, x, y, output, masks
            idx += 1
    eq(next(existing, None), None, "extra queue records")


def match_history(packets, kind, methods):
    # Recompute every choice directly on the received prefix.
    codes = dict.fromkeys(methods, "")
    jobs, public = "", ""
    receipts = []
    for tick, part in enumerate(packets):
        stamp = [s for s, a, b in receipts]
        expected = returning(public, kind)
        reference = [int(expected[j]) for j in stamp]
        pairs = [[row[side] for row in receipts] for side in (1, 2)]
        counts = list(map(sum, pairs))
        last = [max((j for j, value in zip(stamp, col) if value), default=-1) for col in pairs]

        def bigger(data):
            return "." if data[0] == data[1] else "ab"[data.index(max(data))]

        def candidates(good):
            return ("!", "a", "b", ".")[int(good[0]) + 2*int(good[1])]

        strict = candidates([v == reference for v in pairs])
        available = candidates([all(m >= r for m, r in zip(v, reference)) for v in pairs])
        selections = dict(match=strict, recent=bigger(last), most=bigger(counts), cover=available,
                          demand=strict)
        for name in methods:
            letter = selections[name]
            if letter in "ab":
                if name == "demand":
                    hold = jobs.count("1") >= public.count("1") + 2
                else:
                    hold = jobs.count("1") >= counts["ab".index(letter)] + 3
                if hold:
                    letter = letter.upper()
            codes[name] += letter
        jobs += part[0]
        public += part[1]
        if part[2:] != "---":
            receipts.append(tuple(map(int, part[2:])))
    return codes


def digest(data):
    h = sha256()
    for j in range(len(data[0])):
        for col, tag in enumerate("PQR"):
            h.update((tag + "".join(row[j][col] for row in data) + "\n").encode("ascii"))
    return h.hexdigest()


def first_change(a, b):
    return min((i for i, v in enumerate(a) if b[i] != v), default=None)


def trial(word, x, y, output, masks, names, mode, kind):
    n = len(word)
    # Leave space for the final cart even when all work took two ticks.
    done = [occupancy(seq, 2*n+4) for seq in (x, y)]
    outgoing = occupancy(output, n)
    full = [returning(d, kind) for d in done]
    given = full if names == "xy" else full[::-1]
    cause = masks if names == "xy" else [[0, 2, 1, 3][v] for v in masks]
    calls = [j for j, val in enumerate(output) if val is not None]
    late = [j for j in calls if output[j]-j > 2]
    t = min(late, default=None)
    placed = {}
    natural = []
    for j in range(n):
        seen = j + (2 if mode == "d" else 0)
        if seen >= n or (j == 2 and mode == "g"):
            continue
        a, b = int(given[0][j]), int(given[1][j])
        if a != b:
            natural.append(seen+1)
        if mode == "e" and j == 2:
            a += int(names == "xy")
            b += int(names == "yx")
        placed[seen] = str(j)+str(a)+str(b)
    packets = [str(int(j in calls))+outgoing[j]+placed.get(j, "---") for j in range(n)]
    visible = min((j+1 for j, part in enumerate(packets) if part[3] != part[4]), default=None)
    usable = min(natural, default=None)
    d, r = first_change(*done), first_change(*full)
    rank = "-"
    if t is None:
        why = "-"
    else:
        backlog = [sum(j < t <= val for j, val in enumerate(seq) if val is not None) for seq in (x, y)]
        if names == "yx":
            backlog.reverse()
        rank = 0 if backlog[0] == backlog[1] else backlog.index(max(backlog)) + 1
        if any(v <= t for v in natural):
            why = "seen"
        elif r is not None and r < t:
            why = "unseen"
        elif d is None:
            why = "same"
        elif d >= t:
            why = "notyet"
        else:
            why = "erased" if r is None else "later"
    timing = dict(T=digit(t), cause=cause[t] if t is not None else "-", queue=rank, D=digit(d),
                  R=digit(r), usable=digit(usable), observed=digit(visible), why=why)
    return packets, timing, calls, late, cause
