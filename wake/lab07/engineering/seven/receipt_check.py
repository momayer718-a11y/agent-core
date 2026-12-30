"""Second implementation of plate generation, event timing and local responses.

Only standard library imports. Evaluate stored choices against delivered records
without calling a live rule. Sums use Hamming distances, complete sums use the
identity kernel, and competing channels use tables of signs.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, product
import json
from pathlib import Path


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def lines(key):
    with Path(key+".jsonl").open(encoding="utf-8") as stream:
        for row in stream:
            yield json.loads(row)


def load(key):
    return json.loads(Path(key+".json").read_text(encoding="utf-8"))


def settings(held):
    m = 5 if held else 4
    locations = [(i, None) for i in range(m)]
    locations += [(i, j) for i in range(m) for j in range(i+1, m)]
    orders = ["still", "count", "turn", "link"]
    if held:
        orders.extend(["stride", "reverse"])
    for (left, right), sign, order in product(locations, [1, -1], orders):
        if not held:
            yield (4, left, right, sign, order, 6, 2, 8, 3, 9, 0)
            continue
        for wait, lead, slow in product([6, 8], [2, 4], [0, 1]):
            yield (5, left, right, sign, order, wait, lead, 9, 4, 10, slow)


@lru_cache(maxsize=16)
def codes(m, name):
    size = 2**m
    reflected = [0]
    for place in range(m):
        reflected += [2**place+v for v in reversed(reflected)]
    cycle = list(range(size))
    if name == "still":
        cycle = [size-1]*size
    elif name == "turn":
        z = size//4
        cycle = reflected[z:]+reflected[:z]
    elif name == "link":
        tied = [v//4*4 + 3*(v % 2) for v in reflected]
        return tied+reflected+[0]
    elif name == "stride":
        cycle = [(3+5*i) % size for i in cycle]
    elif name == "reverse":
        cycle = [size-1-v for v in reflected]
    else:
        check(name == "count", "tape")
    return cycle*2+cycle[:1]


def bits(indices):
    return sum(2**i for i in indices)


def parse(mask, n):
    check(type(mask) is int and 0 <= mask < 2**n, "bad recorded action")
    return [s == "1" for s in format(mask, "0"+str(n)+"b")[::-1]]


def generate(key, recorded):
    m, left, right, sign, tape, w, k, r, d, c, lag = key
    items = codes(m, tape)
    rows = []
    for i, (job, delayed) in enumerate(zip(items, parse(recorded, len(items)), strict=True)):
        t = int(delayed)*w
        # Equality to the mounted stop determines the shorter clamp travel.
        a = job//(2**left) % 2
        b = 1 if right is None else job//(2**right) % 2
        leave = -k if (a == b) == (sign == 1) else k
        count = min(r, len(range(leave+2, t+1, 2)))
        close = leave
        end = t+r-count+d
        if t < leave:
            close += c
            end += c
        known = end + [0, 64, 128][i % 3] * lag
        rows.append([job, leave, t, count, end, close, known])
    return rows


@lru_cache(maxsize=12)
def matrices(m, rule):
    codeset = range(2**m)
    if rule in ("linear", "coupled"):
        def kernel(x, y):
            dot = m-2*(x ^ y).bit_count()
            return dot if rule == "linear" else dot+(dot**2-m)//2
        return [[kernel(x, y) for y in codeset] for x in codeset]
    degrees = (1, 2) if rule == "limited" else range(m+1)
    columns = [bits(group) for k in degrees for group in combinations(range(m), k)]
    return [[(-1)**((~x & z).bit_count()) for z in columns] for x in codeset]


def moved(messages, mode):
    data = list(messages)
    if mode == "clear":
        return []
    if mode == "omit":
        return data[:-1]
    if mode == "reverse":
        return data[::-1]
    result = []
    for j, entry in enumerate(data):
        source = j
        if mode == "rotate":
            source -= 1
        elif mode == "swap" and len(data) > 1 and j >= len(data)-2:
            source = 2*len(data)-3-j
        result.append((data[source][0], entry[1]))
    return result


def validate(key, rows, rule, *, mode=None, cut=None):
    m, _, _, _, _, w, _, tank, process, _, _ = key
    events = sorted((64*j+x[6], j) for j, x in enumerate(rows))
    strength = [0]*len(matrices(m, rule)[0]) if rule in ("peak", "limited") else None
    readings = Counter()
    marks = {}
    verdicts = defaultdict(int)
    used = []
    old = []
    index = 0
    guard = first = positive = False

    def add(x, impulse):
        if not impulse:
            return
        if strength is not None:
            for j, sign in enumerate(matrices(m, rule)[x]):
                strength[j] += sign*impulse
        else:
            readings[x] += impulse

    for i, row in enumerate(rows):
        while index < len(events) and events[index][0] <= 64*i:
            j = events[index][1]
            check(j < i, "future arrival")
            x, _, t, stock, end, _, _ = rows[j]
            stimulus = stock+stock-t
            used.append((x, stimulus))
            guard |= end-t > tank+process
            positive |= stimulus > 0
            add(x, stimulus)
            index += 1
        if i == cut:
            check(guard, "branch too early")
            old = [position for _, position in events[:index]]
            if mode is not None:
                strength = [0]*len(strength)
                for x, quantity in moved(used, mode):
                    add(x, quantity)
        pattern = row[0]
        if rule == "keep":
            go = False
        elif rule == "current":
            go = pattern % 2 == 1
        elif rule == "permanent":
            go = positive
        elif rule in ("complete", "repeat"):
            go = readings[pattern] > 0
        elif rule in ("linear", "coupled"):
            kernel = matrices(m, rule)[pattern]
            go = sum(val*kernel[j] for j, val in readings.items()) > 0
        else:
            check(rule in ("peak", "limited"), rule)
            high = max(map(abs, strength))
            candidates = [j for j, y in enumerate(strength) if high and abs(y) == high]
            signals = matrices(m, rule)[pattern]
            n_yes = sum(strength[j]*signals[j] > 0 for j in candidates)
            go = n_yes > 0 and n_yes == len(candidates)
            verdict = "empty" if not high else "yes" if go else "no" if not n_yes else "split"
            verdicts[verdict if guard else "before"] += 2**i
            for tag, condition in (("cut", i == cut), ("last", i == len(rows)-1),
                                   ("latch", guard and not first)):
                if condition:
                    marks[tag] = [i, bits(candidates), strength.copy()]
        check(row[2] == (w if guard and not go else 0), (key, rule, mode, i))
        first |= guard
    return dict(markers=marks, votes=dict(verdicts), delivered=old)


def raw_pull(key, rows):
    m = key[0]
    return [sum((2*x[3]-x[2])*(1 if x[0]//(2**j) % 2 else -1) for x in rows[:-1])
            for j in range(m)]


def event_masks(old, rows):
    n = len(rows)
    normal = {i for i, r in enumerate(old) if r[2]}
    actual = {i for i, r in enumerate(rows) if r[2]}
    check(actual <= normal, "extra waiting")
    good = {i for i, r in enumerate(rows) if r[1] < 0}
    order = [r[0] for r in rows]
    fresh = {order.index(y) for y in set(order)}
    late = {i for i, r in enumerate(rows) if r[6] > 64*(n-1-i)}
    changed = normal - actual
    protected = actual - good
    gain = good & changed
    bracket = {i for i in gain if {i-1, i+1} <= protected}
    repeated = {i for i in bracket if any(j > i and order[j] == order[i] for j in gain)}
    data = dict(first_pattern=fresh, old=normal, actual=actual, changed=changed, pending=late,
                protected=protected, opportunity=normal & good, necessary=normal-good,
                gain=gain, mistake=changed-good, missed=good & actual, bracket=bracket,
                fresh_bracket=bracket & fresh, repeated=repeated, target=repeated & fresh)
    return {k: bits(v) for k, v in data.items()}, min(fresh & changed, default=None)
