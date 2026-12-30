"""Independent tick queues, receipt-driven controllers and raw ledger checks.

No imports from the event model. Equal single-round inputs reuse the same
tick simulation. Hidden incoming times can later be held fixed at a cut.
"""

import csv
from functools import cache
from io import StringIO
from itertools import product
from statistics import median


def require(value, label):
    if not value:
        raise ValueError(label)


def clock(arrival, active, cut=0, ghost=None):
    # Work list entries are (gate, job, is_final). A and B start at gate 0.
    releases = {}
    for i, gate in enumerate((0, 0, 1, 2, 3)):
        t = arrival[i] + active[i]
        releases.setdefault(t, []).append((gate, i, i == 1))
    if cut:
        releases.setdefault(ghost, []).append((cut, -1, True))
    queues = [[] for _ in range(5)]
    finish = [None]*5
    for t in range(-1, 15):
        batch = releases.pop(t, [])
        for gate, job, final in batch:
            queues[gate].append((final, job))
        setup = sum(g == 0 for g, j, f in batch) > 1
        for g, line in enumerate(queues):
            if not line or (g == 0 and setup):
                continue
            entry = max(line)
            line.remove(entry)
            final, j = entry
            if j < 0:
                continue
            if final:
                finish[j] = t + 1
            elif cut and g+1 == cut:
                # Keep this completed job's exit time on a free parallel exit.
                finish[j] = t + 2
            else:
                releases.setdefault(t+1, []).append((g+1, j, True))
    require(not any(queues) and not releases and max(finish) < 15, "drain")
    elapsed = tuple(t-r for t, r in zip(finish, arrival))
    # Read the setup from B's time and the queues from each job's receipt.
    require(elapsed[1] in (1, 2), "B")
    require(elapsed[0]-active[0] == 2*elapsed[1], "A")
    record = active[0]*2 + elapsed[1]-1
    for t, w in zip(elapsed[2:], active[2:]):
        q = t-w-2
        require(q in (0, 1), "downstream")
        record = 4*record + 2*w + q
    return record, elapsed, tuple(finish)


clock = cache(clock)


def offsets(key, n, regular=False):
    b, c, d, e, h = key
    return (-(n % 20 == h and not regular),
            0 if n < 6 else int(b[n % len(b)]) * 3,
            *(i+int(w[n % len(w)]) for i, w in enumerate((c, d, e), 1)))


def decisions(b, h, mode):
    # Use actual observed times, not a predicted tie, to update A.
    previous = None
    gaps = []
    remember = False
    answer = []
    for n in range(18):
        row = offsets((b, "0", "0", "0", h), n, mode == "R")
        absolute = n*16 + row[0]
        forced = (mode == "I" or (mode == "D" and n > 5))
        w = int(remember and not forced)
        answer.append(w)
        gap = absolute-previous if previous is not None else 0
        early = len(gaps) >= 3 and gap < median(gaps[-3:])
        if previous is not None:
            gaps.append(gap)
        previous = absolute
        if mode == "M" and early:
            continue
        if mode == "X" and early and n > 5:
            row = row[:1] + (3-row[1],) + row[2:]
        duration = clock(row, (w, 0, 0, 0, 0))[1][0] - w
        if duration > 2:
            remember = True
        elif early and mode not in ("R", "K"):
            remember = False
    return tuple(answer)


decisions = cache(decisions)


def schedule(key, regular):
    return tuple(offsets(key, n, regular) for n in range(18))


def replay(orders, policy, fixed=None, cut=0):
    actions, times, finish = [], [], []
    raw = bytearray()
    next_tail = (0, 0, 0)
    source = (None, 0, 2, 3)[cut]
    for n, r in enumerate(orders):
        waits = (policy[n], 0, *next_tail)
        if fixed and not cut:
            waits = waits[:2]+fixed[0][n][2:]
        ghost = None if not cut else fixed[2][n][source]-1
        value, t, done = clock(r, waits, cut, ghost)
        raw.append(value)
        actions.append(waits)
        times.append(t)
        finish.append(done)
        next_tail = (int(t[2] > waits[2]+2), int(t[3] > waits[3]+2),
                     int(t[4] > waits[4]+2))
    return actions, times, finish, raw.hex()


def words(length):
    options = ["".join(seq) for seq in product("01", repeat=length)]
    side = [w for w in options if length == 2 or w.count("1") in (1, 2)]
    return options, side


def ledgers(payload, length):
    mains, side = words(length)
    for b in mains:
        table = csv.DictReader(StringIO(payload["cases_"+b+".csv"].decode("ascii")))
        for (c, d, e, h), row in zip(product(side, side, side, range(20)), table, strict=True):
            key = b, c, d, e, h
            require([row[p] for p in "bcdeh"] == [b, c, d, e, str(h)], "ordering")
            actual = schedule(key, False)
            nominal = schedule(key, True)
            keep = replay(actual, decisions(b, h, "K"))
            local = replay(actual, decisions(b, h, "L"))
            for mode in "KLMXDIR":
                if mode == "K":
                    result = keep
                elif mode == "L":
                    result = local
                else:
                    result = replay(nominal if mode == "R" else actual, decisions(b, h, mode))
                require(result[-1] == row[mode], (key, mode))
                if mode == "R":
                    base = sum(map(sum, result[1][6:]))
                    require(sum(map(sum, keep[1][6:]))-base == int(row["natural_net"]), key)
            values = []
            for i, p in enumerate("ABCDE"):
                u = [t[i] for t in keep[1][6:]]
                v = [t[i] for t in local[1][6:]]
                diff = [y-x for x, y in zip(u, v)]
                budget = 1 if p == "B" else 3
                nums = [sum(diff), max(v)-max(u),
                        sum(t > budget for t in v)-sum(t > budget for t in u),
                        sum(x < 0 for x in diff), diff.count(0), sum(x > 0 for x in diff)]
                fields = ("total", "worst", "late", "faster", "equal", "slower")
                require([int(row[p+"_"+f]) for f in fields] == nums, (key, p))
                values.append(nums)
            live = 6 <= h <= 16
            act = live and local[0][h+1][0] == 0
            miss = act and local[1][h+1][1] > 1
            valid = act and values[0][0] < 0 and max(values[0][:3]+values[1][:3]) <= 0
            require(row["status"] == ("live" if live else "last" if h == 17 else "absent"), key)
            require([int(row[x]) for x in ("act", "miss", "valid", "net")] ==
                    [act, miss, valid, sum(v[0] for v in values)], key)
            yield key, actual, keep, local, valid, values


if __name__ == "__main__":
    from pathlib import Path

    raw = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_cases_*.csv")}
    print("Tick checks", sum(1 for _ in ledgers(raw, 2)))
