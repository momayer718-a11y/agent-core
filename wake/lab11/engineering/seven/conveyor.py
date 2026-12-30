"""Three-stream work, timed in ticks. Only the external scorer sees all streams."""

from collections import namedtuple
from functools import lru_cache
from itertools import permutations

Job = namedtuple("Job", "arrival ready wait send start done")
WORDS = tuple(permutations((1, 2, 3)))
PORTS = tuple(permutations((0, 1, 2)))
CLOCKS = ((0, 3), (37, 5))
IDS = (0, 1, 2)


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def rings(split):
    def parity(word):
        return sum(a > b for i, a in enumerate(word) for b in word[i+1:]) % 2
    even = [w for w in WORDS if not parity(w)]
    odd = [w for w in WORDS if parity(w)]
    if split == "dev":
        return sorted((even[0], x, j, y, k, z) for j, k in permutations(even[1:])
                      for x, y, z in permutations(odd))
    if split == "main":
        return [(WORDS[0],)+tail for tail in permutations(WORDS[1:])
                if any(parity(x) == parity(y) for x, y in zip((WORDS[0],)+tail, tail+(WORDS[0],)))]
    raise ValueError("unknown split")


def permute(data, ports):
    return tuple(data[k] for k in ports)


def dial(q, ages, ports, clock):
    origin, unit = clock
    tick = origin+(16*q+4)*unit
    return tick, tuple(tick-a*unit for a in permute(ages, ports))


def window(q, ages, hold, omitted=2):
    zero = 16*q
    decision = zero+4
    b = max(decision-ages[j] for j in IDS if j != omitted)+1
    arrival = (zero, b, decision+4)
    ready = (decision, b, decision+4)
    request = (decision+hold, b, decision+4)
    start = [None]*3
    done = [None]*3
    line = []
    delay = 0
    active = None
    for t in range(zero, zero+16):
        if active is not None:
            done[active] = t
            active = None
        fresh = [k for k in (1, 0, 2) if request[k] == t]
        if len(fresh) == 2:
            check(fresh == [1, 0], "unexpected tie")
            delay = 3
        line.extend(fresh)
        if delay:
            delay -= 1
        elif line:
            active = line.pop(0)
            start[active] = t
        if None not in done:
            break
    check(None not in done and not line and active is None, "unfinished work")
    check(len(set(start)) == 3, "double booking")
    return tuple(Job(arrival[k], ready[k], request[k]-ready[k], request[k], start[k], done[k])
                 for k in IDS)


window = lru_cache(maxsize=4096)(window)


def packet(ring, clock=CLOCKS[0]):
    rows = []
    for q, ages in enumerate(ring+ring[:1]):
        task = window(q, ages, 0)[0]
        rows.append((*dial(q, ages, IDS, clock), (task.done-task.send)*clock[1]))
    return tuple(rows)


def habit(clock):
    rows = []
    times = []
    for i in range(6):
        wait = times[0] if i > 1 and times[1] > times[0] else 0
        check(wait % clock[1] == 0, "clock")
        tasks = window(7+i, (2, 2, 2) if i == 0 else (1, 1, 1), wait//clock[1])
        rows.append(tasks)
        times.append((tasks[0].done-tasks[0].send)*clock[1])
    return tuple(rows), rows[-1][0].wait*clock[1]


def closing(ring, offset, count=13):
    return tuple(ring[(offset+i) % len(ring)] for i in range(count))


def elapsed(j):
    return j.done-j.arrival


def grade(old, new):
    result = []
    for k, limit in enumerate((6, 1, 1)):
        a, b = [], []
        for before, after in zip(old, new, strict=True):
            left, right = before[k], after[k]
            check((left.arrival, left.ready) == (right.arrival, right.ready), "unpaired work")
            check(right.arrival <= right.ready <= right.send <= right.start < right.done, "order")
            a.append(elapsed(left))
            b.append(elapsed(right))
        result.append((len(b), sum(b), sum(a)-sum(b), max(b), max(b)-max(a),
                       sum(t > limit for t in b), sum(t > limit for t in b)-sum(t > limit for t in a),
                       sum(l > r for l, r in zip(a, b)), sum(l < r for l, r in zip(a, b))))
    return tuple(result)


def improving(scores):
    if any(s[2] < 0 or s[4] > 0 or s[6] > 0 or s[8] > 0 for s in scores):
        return "harm"
    return "gain" if scores[0][2] > 0 else "flat"
