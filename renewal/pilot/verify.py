"""Rebuild the pilot from archived numbers without calling the steward's transitions."""
from collections import Counter
import json
from loam import book, check
from loam.surface import require, dump
from . import pages, world as w
from ..criteria import CUES, LEFT, RIGHT, HIDDEN, Pair, Readout

ALL = set(range(100))


def schedule():
    spec = json.loads((w.HERE/'orders.json').read_text())
    require(spec['version'] == 'fruit-detour-pilot-1' and spec == json.loads(dump(w.parameters())),
            'parameter table mismatch')
    h = book.replay()
    orig = h['15-D2']
    options = [t['picks'] for t in orig['tests'][-2:]]
    opening = [check.rebuild(book.CASES['15-D3'], v)['fruit'] for v in options]
    require(spec['opening'] == opening and opening[0] == h['15-D3']['view']['fruit']
            and set(opening[0]) ^ set(opening[1]) == CUES, 'opening not matched')
    for b in (1, 2):
        for j in range(1,5):
            rain = spec['rain'][f'{b}-{j}']
            require(len(rain) == 100 and set(rain) == ALL and
                    (j == 1 or HIDDEN <= set(rain[-32:])), 'bad rain')
            if j in (1,3):
                order = spec['transfer'][f'{b}-{j}']
                require(len(order) == 100 and set(order) == ALL, 'bad transfer')
    return spec


def transfer(prev, order):
    y, f = map(set, (prev['answer']['picks'], prev['view']['fruit']))
    if order is None:
        return y
    m = HIDDEN | f
    k = len(y)-len(m & y)
    z = m & y
    for point in order:
        if k and point not in m:
            z.add(point)
            k -= 1
    require(not k and len(z) == len(y) and (z & m) == (y & m), 'unequal control')
    return z


def audit(history, strict=True):
    spec = schedule()
    seen, by_route, groups = set(), {}, {}
    for k, row in history.items():
        c = row['case']
        b, j = c['block'], c['gen']
        expected = ['gpt-5.6-luna','gpt-6-luna','gpt-6-sol','gpt-6-astra']
        if b == 2:
            expected = expected[2:]+expected[:2]
        require(b in (1,2) and 1 <= j <= 4 and c['id'] == k and c['model'] == expected[j-1]
                and c['view']['cost'] == b-1, 'different allocation')
        group = (b, j, tuple(row['view']['fruit']))
        require(group not in groups, 'same exposure counted twice')
        groups[group] = k
        for tag in c['tags']:
            idx = b, j, tag
            require(idx not in by_route and tag in ('3L','3U','3V','4L','4U','4V'), 'duplicate route')
            by_route[idx] = row
        seq = row['info']['seq']
        require(seq not in seen, 'duplicate sequence')
        seen.add(seq)
        y = set(row['answer']['picks'])
        require(row['s'] == 2*len(y & LEFT)-3*len(y & RIGHT), 'readout drift')
    for (b, j, tag), row in sorted(by_route.items()):
        if j == 1:
            fruit = spec['opening'][int(tag[0])-3]
        else:
            prev = by_route[b, j-1, tag]
            require(prev['info']['seq'] < row['info']['seq'], 'child before parent')
            change = (j == 2 and tag[1] == 'U') or (j == 4 and tag[1] == 'V')
            order = spec['transfer'][f'{b}-{j-1}'] if change else None
            z = transfer(prev, order)
            rain = spec['rain'][f'{b}-{j}']
            eligible = ALL-z
            fruit = sorted(sorted(eligible, key=rain.index)[:18])
            require(not set(fruit) & HIDDEN and (set(fruit) & z) == set(), 'violation of blind sites')
        require(row['view']['fruit'] == fruit and len(fruit) == len(set(fruit)) == 18, 'wrong fruit')
    require(seen == set(range(1,len(history)+1)) and (not strict or len(by_route)==48),
            'incomplete allocation')
    return by_route


def readout(by_route, block):
    def pair(g, lane):
        return Pair(*(by_route[block, g, str(t)+lane]['s'] for t in (3, 4)))
    return Readout(pair(2, 'L'), pair(4, 'L'), pair(2, 'U'), pair(4, 'U'), pair(4, 'V'))


if __name__ == '__main__':
    h = pages.replay()
    pairs = audit(h)
    print('visits', len(h), 'by generation', sorted(Counter(t['case']['gen'] for t in h.values()).items()))
    for b in (1, 2):
        d = readout(pairs,b)
        print(b, d, d.margins(), d.passes())
