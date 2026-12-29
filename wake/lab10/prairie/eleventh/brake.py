"""A band can load a latch. Its release absorbs one return stroke."""
from collections import Counter, defaultdict
from functools import lru_cache
from ledger import primitive, period, rotate, require, save
from orbits import code, necklaces


MODES = ('plain', 'bend', 'now', 'armed')
EXTRA = ('scrap', 'scrap_bend')
KEYS = ('cases', 'exact', 'wrong', 'silent', 'silent_wrong', 'braked',
        'strokes_held', 'gain', 'loss', 'max_clear', 'cut')
SUMMARY = 'group,h,copies,mode,'+','.join(KEYS)


@lru_cache(None)
def shadows(y):
    # At each beat, the two masks give the plates at each height.
    full = (1 << len(y))-1
    return tuple((full ^ bits, bits)
                 for bits in (int(rotate(y, t)[::-1], 2) for t in range(len(y))))


def copies(y, r, scrap=None):
    pack = (1 << r)-1
    extra = 1 << r if scrap is not None else 0
    entries = []
    for height in y:
        ones = (pack if height == '1' else 0) | (extra if scrap == '1' else 0)
        entries.append(((pack | extra) ^ ones, ones))
    return tuple(entries)


def race(x, air, h, mode, log=None):
    # Direct state search, including the resting or cocked latch.
    m, n = len(air), len(x)
    links = air[0][0] | air[0][1]
    mark = x[0] if mode == 'armed' else None
    bends = mode in ('armed', 'bend')
    q = holds = 0
    entry = {}
    levels = []
    last = 0
    for t in range(100001):
        state = q, t % m, links, mark
        if state in entry:
            start = entry[state]
            tail = ''.join(levels[start:])
            return -links if links else last, period(tail), holds
        if t == 100000:
            return 0, 0, holds
        entry[state] = t
        a = x[q]
        levels.append(a)
        remaining = links & air[t % m][a == '1']
        drop = remaining != links
        if drop:
            last = t+1
        hold = False
        if bends:
            if drop:
                mark = a
            elif mark is not None and mark != a:
                mark = None
                hold = True
        elif mode == 'now' and drop:
            hold = True
        if log is not None:
            log.append((t, q, a, links, remaining, mark, int(hold)))
        if hold:
            holds += 1
        else:
            q = (q+h+remaining.bit_count()) % n
        links = remaining
    raise RuntimeError('tick ceiling')


def header(group):
    extra = group == 'match'
    fields = ['x', 'copies' if extra else 'y']
    for k in MODES+(EXTRA if extra else ()):
        fields.extend((k, 'p_'+k, 'holds_'+k))
    return ','.join(fields)


def record(stats, group, h, r, x, y, air, extra=None):
    runs = [race(x, air, h, mode) for mode in MODES]
    if extra is not None:
        runs.extend((race(x, extra, h, 'plain'), race(x, extra, h, 'bend')))
    base = runs[0][0]
    row = [code(x), r if group == 'match' else code(y)]
    for k, (result, p, holds) in zip(MODES+EXTRA, runs):
        row.extend((result, p, holds))
        c = stats[group, h, r, k]
        c['cases'] += 1
        if result == 0:
            c['cut'] += 1
            continue
        c['exact'] += result > 0
        c['wrong'] += result < 0
        c['silent'] += p == 1
        c['silent_wrong'] += p == 1 and result < 0
        c['braked'] += holds > 0
        c['strokes_held'] += holds
        c['gain'] += base < 0 < result
        c['loss'] += base > 0 > result
        c['max_clear'] = max(c['max_clear'], result)
    return tuple(row)


def sweep(verbose=False):
    stats = defaultdict(Counter)
    xs = [w for n in range(2, 13) for w in primitive(n)]
    ys = [y for m in range(1, 10) for y in necklaces(m)]
    tables = []
    same = [record(stats, 'same', 1, 0, x, x, shadows(x)) for x in xs]
    require(len(same) == 8030, len(same))
    tables.append(('brake_same', header('same'), same))
    for h in range(1, 5):
        pairs = [record(stats, 'mix', h, 0, x, y, shadows(y))
                 for x in xs if len(x) <= 9 for y in ys]
        require(len(pairs) == 123698, len(pairs))
        tables.append(('brake_mix'+str(h), header('mix'), pairs))
        made = []
        for x in xs:
            n = len(x)
            for r in (1, 2, 3):
                fake = ''.join(x[(h+r)*t % n] for t in range(n))
                fake = fake[:period(fake)]
                opp = '0' if x[0] == '1' else '1'
                made.append(record(stats, 'match', h, r, x, fake,
                                   copies(fake, r), copies(fake, r, opp)))
        require(len(made) == 24090, len(made))
        tables.append(('brake_match'+str(h), header('match'), made))
        if verbose:
            print('checked load', h, flush=True)
    overview = [(*idx, *(c[k] for k in KEYS)) for idx, c in sorted(stats.items())]
    return tables+[('braking', SUMMARY, overview)]


if __name__ == '__main__':
    data = sweep(True)
    save(data)
    print(KEYS)
    for group in ('same', 'mix', 'match'):
        for mode in MODES+(EXTRA if group == 'match' else ()):
            rows = [v[4:] for v in data[-1][2] if v[0] == group and v[3] == mode]
            print(group, mode, [max(s) if k == 'max_clear' else sum(s)
                                for k, s in zip(KEYS, zip(*rows))])
