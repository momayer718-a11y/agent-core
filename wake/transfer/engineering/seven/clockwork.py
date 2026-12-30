"""Tick-by-tick audit. Does not import the study engine or use its transition rules."""

from collections import Counter, defaultdict
import csv
from functools import cache, lru_cache
from io import StringIO
from itertools import product
from pathlib import Path
from statistics import median


def check(condition, issue):
    if not condition:
        raise ValueError(issue)


def clock(route, day, w, cwait, dwait):
    """Times here are offsets from the nominal A ready time."""
    a, b, c, d = day
    first = (a+w, b, c+cwait, d+dwait)
    jobs = ((0, 1, 3 if route[0] == "C" else 4), (0,), (1, 2, 3), (2, 4))
    winners = (1, 0, 2, 2, 3)
    agenda = defaultdict(list)
    for j, when in enumerate(first):
        agenda[when].append((j, 0))
    queues = [[] for _ in winners]
    finishes = [0]*4
    enters = [0]*4
    ret = None
    for tick in range(-1, 11):
        for job, step in agenda.pop(tick, ()):
            queues[jobs[job][step]].append((job, step))
        for gate, line in enumerate(queues):
            if not line or (gate == 0 and first[0] == first[1] == tick):
                continue
            job, step = min(line, key=lambda row: row[0] != winners[gate])
            line.remove((job, step))
            if step == 0:
                enters[job] = tick+1
            if step+1 == len(jobs[job]):
                finishes[job] = tick+1
            elif job == 0 and gate == 1:
                ret = tick+2+int(route[1])
                agenda[ret].append((job, step+1))
            else:
                agenda[tick+1].append((job, step+1))
    check(not any(queues) and not agenda and max(finishes) < 11, "uncleared round")
    front = enters[0]-first[0]
    delay = finishes[0]-ret-1
    cq, dq = (enters[i]-first[i]-1 for i in (2, 3))
    check(front in (1, 3) and delay in (0, 1) and cq in (0, 1) and dq in (0, 1), "clock")
    bits = (w, int(front == 3), delay, cwait, cq, dwait, dq)
    letter = int("".join(str(n) for n in bits), 2)
    times = tuple(end-start for end, start in zip(finishes, day))
    return letter, times, (cq, dq), front, delay


clock = cache(clock)


def stream(key, regular=False, swap=False):
    b, c, d, shift, h = key
    size = len(b)
    prep = (1, 1, 2) if size == 3 else (1, 1, 2, 2)
    result, gaps = [], []
    last = None
    for n in range(6+15*size):
        pos = n % size
        second = shift+int(swap and n >= 6+10*size)
        cue = prep[pos], prep[(pos+second) % size]
        row = (-int(not regular and n % 5 == h), 3*int(n >= 6 and b[pos] == "1"),
               1+int(c[pos]), 2+int(d[pos]))
        current = n*16+6+row[0]
        short = len(gaps) >= 3 and current-last < median(gaps[-3:])
        if last is not None:
            gaps.append(current-last)
        last = current
        result.append((row, cue, short))
    return result


def projected(items, query):
    scores = {}
    claims = {}
    columns = [((), 1), ((0,), 2), ((1,), 4), ((0, 1), 8)]
    for subset, bit in columns:
        groups = defaultdict(list)
        for name, good in items:
            groups[tuple(name[k] for k in subset)].append(good)
        scores[subset] = sum(min(g.count(True), g.count(False)) for g in groups.values())
        match = groups.get(tuple(query[k] for k in subset), [])
        claims[subset] = len(match) >= 2 and all(match)
    best = [s for s in scores if scores[s] == min(scores.values())]
    chosen = [s for s in best if not any(set(t) < set(s) for t in best)]
    win = all(claims[s] for s in chosen)
    novel = all(query != name for name, good in items)
    return 8*sum(bit for s, bit in columns if s in chosen)+128*novel+int(win)


projected = lru_cache(maxsize=65536)(projected)


def ballot(items, query):
    primary = projected(items, query)
    omitted = projected(items[:-1], query)
    scrambled = tuple((name, items[i-1][1]) for i, (name, good) in enumerate(items))
    alternate = projected(scrambled, query)
    return primary + 2*(omitted % 2) + 4*(alternate % 2)


ballot = lru_cache(maxsize=65536)(ballot)


def run(program, route, mode, start=None, shadow=False):
    default = 0
    tail = (0, 0)
    history = []
    receipt, costs, seen, responses, proposals, states = [], [], [], [], [], []
    trigger = None
    for n, (day, cue, short) in enumerate(program):
        states.append(tail)
        w = default
        if mode in ("X", "Y"):
            value = ballot(tuple(history[-6:]), cue)
            proposals.append(value)
            if default and not short and value % 2:
                if trigger is None:
                    trigger = n
                w = int(shadow)
        if mode == "I" or (mode == "N" and not short):
            w = 0
        if mode == "P" and start is not None and n >= start:
            w = 0
        code, price, tail, front, end = clock(route, day, w, *tail)
        receipt.append(code)
        costs.append((price[0]+sum(cue), *price[1:]))
        if front > 1:
            default = 1
        seen.append((w, front))
        responses.append(end)
        # Store only after the following two completion events actually occur.
        j = n-2
        if j >= 0 and program[j][2] and seen[j][0] == 1:
            ok = seen[j][1] == 1
            if mode == "Y":
                ok = ok and sum(responses[n-1:n+1]) <= sum(responses[j-2:j])
            history.append((program[j][1], ok))
    return bytes(receipt), bytes(proposals), trigger, states, costs


def read(payload, name):
    return csv.DictReader(StringIO(payload[name].decode("ascii")))


def ordered(length):
    strings = ["".join(w) for w in product("01", repeat=length)]
    side = [s for s in strings if s == "1"*length or s.count("1") <= 1]
    for key in product(strings, side, side, range(length), range(5)):
        for route in ("C0", "C1", "D1"):
            yield key, route


def files(payload, kind):
    for name in sorted(payload):
        if name.startswith(kind+"_") and name[2] in "01":
            yield from read(payload, name)


def classify(program, route, log):
    trace, opinions, first, states, _ = log
    lo = 6+10*((len(program)-6)//15)
    indices = range(lo, len(program))
    act = [i for i in indices if trace[i] < 64]
    appropriate = []
    for i in indices:
        if not program[i][2]:
            old = clock(route, program[i][0], 1, *states[i])[1]
            new = clock(route, program[i][0], 0, *states[i])[1]
            if old[0] > new[0] and old[1] >= new[1]:
                appropriate.append(i)
    isolated = [i for i in indices if lo < i < len(trace)-1
                and trace[i-1] >= 64 > trace[i] and trace[i+1] >= 64]
    reuse = 0
    for i in isolated:
        cue = program[i][1]
        if program[i+1][1] == cue or program[i+1][2]:
            continue
        for j in range(i+2, len(trace)):
            if not program[j][2] and program[j][1] == cue:
                reuse += j in act and opinions[i] % 8 != 7
                break
    return [str(isolated[0]) if isolated else "", str(len(isolated)),
            str(len(set(act) & set(appropriate))), str(len(set(act)-set(appropriate))),
            str(len(set(appropriate)-set(act))), str(reuse)]


def audit_first(payload, length):
    total = Counter()
    for (key, route), row in zip(ordered(length), files(payload, "x"), strict=True):
        name = "_".join(map(str, key))
        check([row["case"], row["route"]] == [name, route], name)
        calendar = stream(key)
        x = run(calendar, route, "X")
        check(x[0].hex() == row["X"] and x[1].hex() == row["votes"], (name, route, "X"))
        for label in "IKNRP":
            data = stream(key, True) if label == "R" else calendar
            trial = run(data, route, "K" if label == "R" else label, start=x[2])
            check(trial[0].hex() == row[label], (name, route, label))
        result = classify(calendar, route, x)
        check(list(row.values())[-6:] == result, (name, route, result))
        total[route] += 1
    check(list(total.values()) == [{3: 3000, 4: 11520}[length]]*3, "first coverage")
    return dict(total)


if __name__ == "__main__":
    print(audit_first({p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_x_*.csv")}, 3))
