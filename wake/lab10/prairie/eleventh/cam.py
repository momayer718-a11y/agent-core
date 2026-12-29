"""Direct dynamics. A contact only experiences the two current heights."""
from collections import Counter
from math import lcm
from typing import NamedTuple
from ledger import primitive, require, rotate, save


DRIVES = ('live', 'one', 'two', 'late')
LIMIT = 100000


def raise_plates(height, backgrounds, t, driven):
    return [height]*driven+[w[t % len(w)] for w in backgrounds]


class Run(NamedTuple):
    entry: int
    cycle: int
    clear: int
    losses: tuple
    active: tuple
    seen: int
    changed: int
    path: list


def play(cam, outside, drive='live', driven=1):
    n = len(cam)
    common = lcm(*(len(w) for w in outside))
    q = 0
    held = tuple(range(driven+len(outside)))
    snapped = [-1]*len(held)
    past, path = {}, []
    for t in range(LIMIT+1):
        z = q, t % common, held
        if z in past:
            start = past[z]
            a = cam[q]
            b = str(1-int(a))
            normal = raise_plates(a, outside, t, driven)
            pushed = raise_plates(b, outside, t, driven)
            seen = sum(normal[j] == a for j in held)
            moved = sum(normal[j] != pushed[j] for j in held)
            require(seen == len(held) and moved == driven, z)
            drops = tuple(snapped[driven:])
            left = tuple(j-driven for j in held if j >= driven)
            clear = -1 if left else 1+max(drops, default=-1)
            return Run(start, t-start, clear, drops, left, seen, moved, path)
        if t == LIMIT:
            return Run(-1, -1, -1, tuple(snapped[driven:]), (), -1, -1, path)
        past[z] = t
        level = cam[q]
        heights = raise_plates(level, outside, t, driven)
        remaining = []
        for j in held:
            if heights[j] == level:
                remaining.append(j)
            else:
                snapped[j] = t
        if drive == 'live':
            step = len(remaining)
        elif drive == 'late':
            step = len(held)
        elif drive in ('one', 'two'):
            step = 1 if drive == 'one' else 2
        else:
            raise ValueError(drive)
        path.append((t, q, level, ''.join(heights[driven:]), held, tuple(remaining), step))
        q = (q+step) % n
        held = tuple(remaining)
    raise RuntimeError('unreachable')


DETAIL = ('n,cam,drive,entry,cycle,clear,break_ticks,last_break,kept,'
          'natural_match,follow_flip,drop_times')
SUMMARY = ('n,drive,cases,exact,keep_zero,keep_other,cut,live_win,live_loss,'
           'max_clear,max_ticks')


def sweep():
    rows, totals = [], []
    for n in range(1, 13):
        stats = {mode: Counter() for mode in DRIVES}
        for word in primitive(n):
            surroundings = [rotate(word, i) for i in range(n)]
            outcomes = {k: play(word, surroundings, k) for k in DRIVES}
            live = outcomes['live']
            for mode, out in outcomes.items():
                removed = [v for v in out.losses if v >= 0]
                rows.append((n, word, mode, out.entry, out.cycle, out.clear,
                             len(set(removed)), max(removed, default=-1),
                             ' '.join(map(str, out.active)), out.seen, out.changed,
                             ' '.join(map(str, out.losses))))
                a = stats[mode]
                a['cases'] += 1
                if out.entry < 0:
                    a['cut'] += 1
                    continue
                require(len(out.active) <= 1, (word, mode, out.active))
                a['exact'] += int(not out.active)
                a['keep_zero'] += int(0 in out.active)
                a['keep_other'] += int(bool(out.active) and 0 not in out.active)
                if live.entry >= 0:
                    a['live_win'] += int(not live.active and bool(out.active))
                    a['live_loss'] += int(bool(live.active) and not out.active)
                a['max_clear'] = max(a.get('max_clear', -1), out.clear)
                a['max_ticks'] = max(a['max_ticks'], len(out.path))
        for k in DRIVES:
            totals.append((n, k, *(stats[k][c] for c in SUMMARY.split(',')[2:])))
    require(len(rows) == 8032*4, len(rows))
    return [('contacts', DETAIL, rows), ('rates', SUMMARY, totals)]


if __name__ == '__main__':
    tables = sweep()
    save(tables)
    for mode in DRIVES:
        group = [r for r in tables[1][2] if r[0] > 1 and r[1] == mode]
        print(mode, [sum(r[i] for r in group) for i in range(2, 9)])
        if mode == 'live':
            print(SUMMARY)
            for r in group:
                print(*r)
