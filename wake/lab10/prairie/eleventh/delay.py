"""Finite delay line with local breakaway ties. A beat is synchronous."""
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement
from math import lcm
from ledger import period, primitive, require, rotate, save, words


MODES = ('plain', 'bend', 'now', 'bundle')
GROUPS = ('bare', 'shadow', 'twins', 'other')


def past(x, depth):
    return (x*depth)[-depth:]


def cases(group):
    ys = [w for m in range(1, 7) for w in primitive(m)]
    for n in range(2, 8 if group == 'other' else 10):
        for x in primitive(n):
            if group in ('bare', 'shadow'):
                for depth in range(1, 5):
                    for d in range(depth+1):
                        for memory in words(depth):
                            yield x, memory, (d,), '' if group == 'bare' else rotate(x, -d)
            elif group == 'twins':
                for lags in combinations_with_replacement(range(4), 2):
                    yield x, past(x, 3), lags, '*'
            elif group == 'other':
                for d in range(4):
                    for y in ys:
                        yield x, past(x, 3), (d,), y
            else:
                raise ValueError(group)


@lru_cache(None)
def layout(depth, lags, others):
    # Each board occupies depth+1 consecutive bits, lowest lag first.
    w = depth+1
    region = (1 << w)-1
    size = w*(len(lags)+others)
    all_ties = (1 << size)-1
    repeat = all_ties//region
    true_space = (1 << (w*len(lags)))-1
    match = []
    for tape in range(1 << w):
        # All boards compare with the same moving record. External
        # columns are provisionally low, then complemented if high.
        plates = sum(region << (w*j) for j, d in enumerate(lags)
                     if (tape >> d) & 1)
        match.append(all_ties ^ (tape*repeat) ^ plates)
    return all_ties, true_space, tuple(match)


@lru_cache(None)
def forcing(depth, lags, pattern, x):
    w = depth+1
    if pattern == '*':
        waves = tuple(rotate(x, j) for j in range(len(x)))
    else:
        waves = (pattern,) if pattern else ()
    size = lcm(*(len(u) for u in waves))
    high = tuple(sum(((1 << w)-1) << (w*(j+len(lags)))
                     for j, y in enumerate(waves) if y[t % len(y)] == '1')
                 for t in range(size))
    return layout(depth, lags, len(waves)), high


@lru_cache(None)
def response(depth, lags):
    # Observer: flip a single impulse. The other beam values are clamped.
    # For a pure delay, all shared surrounding values cancel.
    low = '0'*(depth*2+1)
    high = '0'*depth+'1'+'0'*depth
    changed = 0
    for j, hidden in enumerate(lags):
        for dt in range(depth+1):
            index = depth+dt-hidden
            if low[index] != high[index]:
                changed |= 1 << (j*(depth+1)+dt)
    return changed


def run(x, memory, lags, pattern, mode, pinned=False, log=None):
    depth = len(memory)
    (full, body, match), wind = forcing(depth, lags, pattern, x if pattern == '*' else '')
    target = response(depth, lags)
    if pinned:
        require(len(lags) == 1 and pattern not in ('', '*'), lags)
        full = (1 << lags[0])*(1+(1 << (depth+1)))
    held, mask = full, (1 << depth)-1
    history = int(memory, 2)
    q = last = stops = 0
    mark = -1
    seen, trace = {}, []
    n, m = len(x), len(wind)
    for t in range(100001):
        state = q, history, t % m, held, mark
        if state in seen:
            require(held & target == target, (x, lags, held, target))
            error = held ^ target
            result = -error if error else last
            tail = ''.join(trace[seen[state]:])
            return result, period(tail), stops, t
        if t == 100000:
            return 0, 0, stops, t
        seen[state] = t
        trace.append(x[q])
        beam = int(x[q])
        line = (history << 1) | beam
        keep = held & (match[line] ^ wind[t % m])
        drop = held != keep
        if drop:
            last = t+1
        stall = False
        if mode in ('bend', 'bundle'):
            if drop:
                mark = beam
            elif mark == 1-beam:
                stall = True
                mark = -1
        elif mode == 'now':
            stall = drop
        else:
            require(mode == 'plain', mode)
        if log is not None:
            log.append((t, q, beam, line, held, keep, mark, int(stall)))
        if stall:
            stops += 1
        elif keep:
            q = (q+(keep.bit_count() if mode == 'bundle' else 1)) % n
        history = line & mask
        held = keep
    raise RuntimeError('tick ceiling')


ITEMS = ('cases', 'exact', 'wrong_delay', 'outside', 'both', 'silent',
         'wrong_silent', 'braked', 'total_holds', 'max_clear', 'max_ticks', 'cut')
ENTRY = 'x,history,lags,y'
HEADER = ENTRY+','+','.join(k+',p_'+k+',holds_'+k for k in MODES)
SUMMARY = 'group,drive,'+','.join(ITEMS)


def update(c, data, body):
    outcome, p, holds, ticks = data
    c['cases'] += 1
    if p == 0:
        c['cut'] += 1
        return
    wrong = max(0, -outcome)
    lag = bool(wrong & body)
    external = bool(wrong & ~body)
    c['exact'] += not wrong
    c['wrong_delay'] += lag
    c['outside'] += external
    c['both'] += lag and external
    c['silent'] += p == 1
    c['wrong_silent'] += wrong > 0 and p == 1
    c['braked'] += holds > 0
    c['total_holds'] += holds
    c['max_clear'] = max(c['max_clear'], outcome)
    c['max_ticks'] = max(c['max_ticks'], ticks)


def sweep(verbose=False):
    tables, summary, pins = [], [], []
    pin_counts = Counter()
    for group, total in zip(GROUPS, (124672, 124672, 9740, 97520)):
        stats = {k: Counter() for k in MODES}
        rows = []
        for x, memory, lags, y in cases(group):
            depth = len(memory)
            inner = (1 << ((depth+1)*len(lags)))-1
            key = (x, memory, ' '.join(map(str, lags)), y)
            row = list(key)
            for mode in MODES:
                trial = run(x, memory, lags, y, mode)
                update(stats[mode], trial, inner)
                row.extend(trial[:3])
            rows.append(tuple(row))
            if group == 'shadow' and memory == past(x, depth):
                pinned = run(x, memory, lags, y, 'bend', True)
                update(pin_counts, pinned, inner)
                pins.append((*key, *pinned[:3]))
        require(len(rows) == total, (group, len(rows)))
        for j in range(0, len(rows), 45000):
            tables.append(('delay_'+group+str(1+j//45000), HEADER, rows[j:j+45000]))
        for mode, c in stats.items():
            values = (group, mode, *(c[k] for k in ITEMS))
            summary.append(values)
            if verbose:
                print(*values, flush=True)
        forcing.cache_clear()
    require(len(pins) == 13636, len(pins))
    summary.append(('shadow', 'pin', *(pin_counts[k] for k in ITEMS)))
    tables.append(('pinned', ENTRY+',pin,p_pin,holds_pin', pins))
    tables.append(('delay', SUMMARY, summary))
    return tables


if __name__ == '__main__':
    print(SUMMARY)
    save(sweep(True))
