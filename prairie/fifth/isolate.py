"""A single round of interference. No new car samples."""
from collections import defaultdict, Counter
import csv
from contact import demand, emit, ROOT, table, start


def release(n, init, occupancy, horizon):
    v = init
    seen = {}
    for tick in range(1, horizon+1):
        v ^= demand(n, v) & ~(occupancy if tick == 1 else 0)
        if not demand(n, v):
            return tick, v, 0
        if v in seen:
            period = tick-seen[v]
            for _ in range((horizon-tick) % period):
                v ^= demand(n, v)
            return -1, v, period
        seen[v] = tick
    return -1, v, 0


def single():
    for n in range(3, 66):
        for phase in (0, 1):
            for site in range(-1, n):
                tick, v, period = release(n, phase*((1<<n)-1), 0 if site < 0 else 1<<site, 4*n)
                yield n, phase, site, tick, format(v, '0%db'%n)[::-1], period


def first_round():
    data = defaultdict(dict)
    with (ROOT/'contact.csv').open() as f:
        for r in csv.DictReader(f):
            data[int(r['seed'])][r['arm']] = r
    for seed, group in data.items():
        density = int(group['apart']['density'])
        a, b = start(16, density, seed)
        tick, v, period = release(16, 0, (a|b) & 65535, 1280)
        c, h = group['cars'], group['both']
        same = lambda row: int(tick > 0 and int(row['settled']) > 0 and v == int(row['final_lamps']))
        yield (seed, density, (a|b)&65535, tick, v, period, same(c), same(h),
               int(min(int(c['settled']), int(h['settled'])) > 0 and c['final_lamps'] == h['final_lamps']))


if __name__ == '__main__':
    rows = list(single())
    emit('isolate.csv', table('n phase column settled pattern period', rows))
    sample = list(first_round())
    emit('probe.csv', table('seed density mask settled last period first_cars first_both cars_both', sample))
    classes = defaultdict(lambda: defaultdict(set))
    for n, phase, col, t, code, period in rows:
        if col == -1:
            assert period == 2 and t == -1
        else:
            assert t > 0 and period == 0
            for p in (phase, 2):
                classes[n,p][code].add(col)
    for n in (3, 4, 5, 6, 7, 8, 15, 16, 64, 65):
        print(n, [(len(classes[n,p]), Counter(map(len, classes[n,p].values()))) for p in (0,1,2)])
    for phase in (0,1):
        print('wrong classes', phase, [n for n in range(3,66)
              if len(classes[n,phase]) != (n if n%2 else 2)])
    print('first round', sum(x[3]>0 for x in sample), *[sum(x[i] for x in sample) for i in (6,7,8)])
