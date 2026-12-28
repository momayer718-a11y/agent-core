"""Run in place with python3.14 -B verify.py. Standard library, read only."""
from collections import Counter
from csv import DictReader
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import median

import boundary
import phases
import stress
import traffic
from example import example

ROOT = Path(__file__).resolve().parent


def replay(name, gen):
    data = traffic.encode(gen())
    if data != (ROOT/(name+'.csv')).read_bytes():
        raise ValueError(name + ' differs from replay')
    rows = list(DictReader(data.decode().splitlines()))
    print(name, len(rows), 'rows verified', flush=True)
    return rows


def inspect_cuts(rows):
    assert len({r['seed'] for r in rows}) == 480
    for n in (24, 48):
        eligible = [r for r in rows if int(r['n']) == n and r['arm']]
        arms = [[r for r in eligible if r['arm'] == arm] for arm in ('arc', 'stride', 'draw')]
        for group in arms:
            stops = [r for r in group if int(r['stop'])]
            assert all(int(r['recovered']) == (int(r['stop']) == 0) for r in group)
            assert all(0 < int(r['hit']) < int(r['stop']) for r in stops)
            assert all(int(r['hit']) == -1 for r in group if not int(r['stop']))
            print(n, group[0]['arm'], 'in/recovered/early/lag/zero overlap',
                  len(group), len(group)-len(stops), sum(int(r['hit']) <= n for r in stops),
                  median(int(r['stop'])-int(r['hit']) for r in stops),
                  sum(int(r['shared']) == 0 for r in stops))
        for group in arms[1:]:
            assert [r['seed'] for r in group] == [r['seed'] for r in arms[0]]
            print('paired', Counter((x['recovered'], y['recovered']) for x, y in zip(arms[0], group)))


def spot(n, seed):
    """Cross-check preparation and scan for cycles after cutting, using cell updates."""
    st = traffic.initial(n, seed)
    b = phases.unpack(n, st)
    for t in range(50*n):
        b, moved = phases.scalar(n, b, 0 if t < 2*n else None)
        if t >= 2*n and not moved:
            break
    state, stop, ring, status = traffic.candidate(n, seed)
    assert status == 'in' and stop == t+1-2*n and phases.pack(b) == state
    if seed >= 61000:
        counts = phases.lanes(n, state)
        _, u, v = phases.best(n, counts)
        flow = phases.layout(n, counts, u, v)
        for x in (flow, phases.reflect(n, flow)):
            y = phases.unpack(n, x)
            total = sum(counts)-phases.best(n, counts)[0]
            first_slow = 0
            for t in range(1, n+1):
                y, moved = phases.scalar(n, y)
                if not first_slow and moved < total:
                    first_slow = t
            assert first_slow == (0 if x == flow else 1)
        return
    start = Random(seed+90000).randrange(len(ring))
    remove = (ring[start:]+ring[:start])[:len(ring)//4]
    b = tuple(0 if i in remove else car for i, car in enumerate(b))
    new = phases.pack(b)
    hit, total, stop = -1, 0, 0
    for t in range(1, 48*n+1):
        b, moved = phases.scalar(n, b)
        if t > 48*n-96:
            total += moved
        if hit == -1:
            x = phases.pack(b)
            if any(traffic.mixed(x, c) for c in traffic.rings(n, x)):
                hit = t
        if not moved:
            stop = t
            break
    row = traffic.observe(n, new, ring, 48*n)
    assert [stop, total, hit] == [row[0], row[1], row[3]]


def inspect_designs(rows):
    assert len({r['seed'] for r in rows}) == 320
    for n in (24, 48):
        group = [r for r in rows if r['status'] == 'in' and int(r['n']) == n]
        losses = [int(r['lost']) for r in group]
        for r in group:
            assert int(r['slow']) == 0 and int(r['mirror_slow']) == 1
            assert int(r['moves']) == int(r['mirror_moves']) == 96*(int(r['cars'])-int(r['lost']))
        print(n, 'in/no loss/median/max/within 2%', len(group), losses.count(0),
              median(losses), max(losses), sum(50*int(r['lost']) <= int(r['cars']) for r in group))


def count_by_support(n):
    """Alternate combinatorial count, no board generation or movement."""
    allowed = {}
    exact = {}
    phaseset = set(range(n))
    for size in range(n+1):
        for subset in combinations(range(n), size):
            s = frozenset(subset)
            choices = sum(all((i+1) % n not in p for i in p)
                          for k in range(size+1) for p in combinations(subset, k))
            allowed[s] = choices**n
            exact[s] = allowed[s]-sum(count for t, count in exact.items() if t < s)
    return sum(count*allowed[frozenset(phaseset-s-{(i+1) % n for i in s})]
               for s, count in exact.items())


def inspect_probes(rows):
    for r in rows:
        n, k = int(r['n']), int(r['k'])
        loss = int(r['initial_loss'])+int(r['pre_loss'])
        assert r['result'] == 'full'
        if r['target'] in ('none', 'mirror'):
            assert loss == (0 if r['target'] == 'none' else n*k)
            assert int(r['pre']) == 0
        elif r['style'] == 'max':
            assert loss == 2*n*k and int(r['pre']) == n-1
        else:
            assert loss == (n+1 if r['target'] == 'E' else 1)


def check_witness(n, text):
    b = tuple(map(int, text))
    assert len(b) == n*n
    cars = n*n-b.count(0)
    for _ in range(2):
        b, _ = phases.scalar(n, b, 0)
    seen = {}
    missed = 0
    for t in range(1025):
        if b in seen:
            start, past = seen[b]
            loss = missed-past
            kind = 'stop' if loss == (t-start)*cars else ('slow' if loss else 'full')
            print(n, text, kind, 'pre/period/loss', start, t-start, loss)
            return kind
        seen[b] = t, missed
        b, moved = phases.scalar(n, b)
        missed += cars-moved
    return 'unknown'


def inspect_boundary(single, double):
    for n in (3, 4, 5):
        one = [r for r in single if int(r['n']) == n]
        two = [r for r in double if int(r['n']) == n]
        assert sum(int(r['count']) for r in one) == count_by_support(n)
        assert all(r['result'] == 'full' for r in one)
        counts = Counter()
        for target in ('E', 'S'):
            assert sum(int(r['count']) for r in one if r['target'] == target) == sum(
                int(r['count']) for r in two if r['target'] == target)
        for r in two:
            counts[r['result']] += int(r['count'])
            assert r['predicted_loss'] == r['actual_loss']
            assert all(int(r[k]) == 0 for k in ('set_errors', 'repeat_errors', 'total_errors'))
            if r['witness']:
                assert check_witness(n, r['witness']) == r['result']
        print(n, count_by_support(n), 'one gate round all full, two gate rounds', dict(counts))
    assert (ROOT/'example.svg').read_bytes() == example()


def main():
    if not __debug__:
        raise RuntimeError('Run without optimization flags')
    inspect_cuts(replay('cuts', traffic.cuts))
    inspect_designs(replay('designs', phases.designs))
    for n, seed in ((24, 51000), (24, 51031), (48, 52145), (24, 61002), (48, 62009)):
        spot(n, seed)
    for row in replay('small', phases.small):
        if row['measure'].endswith('_errors'):
            assert int(row['value']) == 0
    inspect_probes(replay('probes', stress.probes))
    inspect_boundary(replay('exhaustive', stress.exhaustive), replay('boundary', boundary.boundary))
    print('OK 480 + 320 maps, 19683 boards, 1451001 single and 429268 double exposures')


if __name__ == '__main__':
    main()
