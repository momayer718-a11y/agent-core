"""On an emptied floor exchange the last compression, without touching the past."""

from bisect import bisect_left
from collections import Counter, defaultdict
import csv
import io

from costs import word
from experiment import table


def cells(raw, source):
    return csv.DictReader(io.StringIO(raw[source + ".csv"].decode("ascii")))


def unpack(s):
    return tuple(bytes.fromhex(s[1:]))


def read_times(row):
    return tuple(unpack(row["start_" + s]) for s in "ab")


def last(stamp, t):
    prior = int(stamp[1:], 16) & ((1 << t) - 1)
    return prior.bit_length() - 1


def warm(gate, old, t):
    return int(gate == "memory" and old >= 0 and t - old <= 5)


def suffix(gate, phase, dates, t, own, memory):
    """Keep completions before t, all later admissions immediate, copy one mark."""
    starts, admissions = [], []
    for p in (0, 1):
        i = bisect_left(dates[p], t)
        if i and own[p][i-1] >= t:
            raise ValueError("floor not empty")
        starts.append(list(own[p][:i]))
        admissions.extend((r, (r + phase + p) % 2, p) for r in dates[p][i:])
    admissions.sort()
    closed, previous = set(), None
    for at, _, p in admissions:
        if at == previous:
            if gate != "rigid":
                closed.add(at)
            if warm(gate, memory, at):
                closed.add(at+1)
            memory = at
        previous = at
    begin = t
    for at, _, p in admissions:
        begin = max(begin, at)
        while begin in closed:
            begin += 1
        starts[p].append(begin)
        begin += 1
    return tuple(tuple(x[bisect_left(d, t):]) for d, x in zip(dates, starts))


def gains(a, b, present):
    return tuple(a[p][0] - b[p][0] if p in present else "" for p in (0, 1))


def spare(before, after):
    return int(all(int(before["total_" + p]) > int(after["total_" + p])
                   and all(int(before[k + p]) >= int(after[k + p]) for k in ("worst_", "late_"))
                   for p in "ab"))


def check_trace(info, base, pulse):
    gate, phase = info["gate"], int(info["phase"])
    dates = tuple(unpack(info[k]) for k in "ab")
    at, who, j = (int(pulse[k]) for k in ("at", "who", "idx"))
    now, delayed = read_times(base), read_times(pulse)
    key = {"case": info["case"], "at": at, "who": who, "idx": j}
    detail = []
    paid = now[who][j] < delayed[who][j]
    for t in sorted(set(sum(dates, ()))):
        if t <= at:
            continue
        indices = [bisect_left(d, t) for d in dates]
        if any(i and max(now[p][i-1], delayed[p][i-1]) >= t for p, i in enumerate(indices)):
            continue
        present = {p for p in (0, 1) if t in dates[p]}
        saved = last(base["collide"], t), last(pulse["collide"], t)
        pair = (now, delayed)
        tails = tuple(tuple(v[p][i:] for p, i in enumerate(indices)) for v in pair)
        restore, swap, clear = [
            tuple(suffix(gate, phase, dates, t, v, stamp) for v, stamp in zip(pair, marks))
            for marks in (saved, saved[::-1], (-1, -1))]
        if restore != tails or swap != tails[::-1] or clear[0] != clear[1]:
            raise ArithmeticError("suffix depends on more than the mark")
        diff = gains(*restore, present)
        states = tuple(warm(gate, stamp, t) for stamp in saved)
        expected = (states[0] - states[1]) if len(present) == 2 else 0
        if any((diff[p] > 0) - (diff[p] < 0) != expected for p in present):
            raise ArithmeticError("sign prediction failed")
        if paid and expected > 0:
            raise ArithmeticError("costly benefit in the original gates")
        row = key | {"u": t, "old_now": saved[0], "old_wait": saved[1],
                     "hot_now": states[0], "hot_wait": states[1]}
        for label, gap in (("gain", diff), ("swap", gains(*swap, present)),
                           ("clear", gains(*clear, present))):
            row[label + "_a"], row[label + "_b"] = gap
        detail.append(row)
    seen = tuple(x + 1 for x in now[who][:j] if x < at)
    head = key | {"gate": gate, "arrivals": word(dates[who][:j+1]),
                  "returns": word(seen), "actions": "w" + "0" * j,
                  "wait_wins": spare(base, pulse), "now_wins": spare(pulse, base),
                  "focal": now[who][j] - delayed[who][j], "clear_ticks": len(detail)}
    return head, detail


def residue(raw):
    out = {}
    grouped = []
    for batch in ("dev", "hold"):
        roster = {r["case"]: r for r in cells(raw, batch + "_cases")}
        bases = {r["case"]: r for r in cells(raw, batch + "_now")}
        events, hand = [], []
        bins = defaultdict(Counter)
        for pulse in cells(raw, batch + "_pulse"):
            k = pulse["case"]
            fork, detail = check_trace(roster[k], bases[k], pulse)
            identity = tuple(fork[f] for f in ("gate", "arrivals", "returns", "actions"))
            fork["group"] = bins[identity].setdefault("group", len(bins))
            bins[identity]["n"] += 1
            for label in ("wait_wins", "now_wins"):
                bins[identity][label] += fork[label]
            events.extend(detail)
            hand.append(fork)
        for (gate, _, _, _), counts in bins.items():
            mixed = int(counts["wait_wins"] > 0 and counts["now_wins"] > 0)
            grouped.append({"batch": batch, "gate": gate, **counts, "opposite": mixed})
        out[batch + "_clear.csv"] = table(events)
        out[batch + "_prefix.csv"] = table(hand)
    out["prefix_groups.csv"] = table(grouped)
    return out
