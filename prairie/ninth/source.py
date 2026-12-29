"""Group the previously sealed starts without consulting the outcomes of new faults."""
from collections import Counter, defaultdict
from world import ROOT, after_contact, masks, read, table, walk, canonical, classify

COLUMNS = 'life ring seed target count heavy light hit period'


def source():
    groups = defaultdict(list)
    for row in read('../eighth/visit.csv'):
        r = {k: int(v) for k, v in row.items()}
        if min(r[k] for k in 'miss mute dry one stop ban'.split()) > 0:
            groups[r['life'], r['ring']].append(r)
    for (life, key), batch in sorted(groups.items()):
        first = batch[0]
        seed, target = first['seed'], first['target']
        a, b = masks(seed)
        expected = None
        for v in batch:
            assert (v['seed'], v['target']) == (seed, target)
            s = after_contact(a, b, life, v['heavy'], v['light'], v['hit'], target)
            pre, tail = walk(b, life, target, s)
            assert all(row[2][target] for row in pre+tail)
            assert len(tail) == v['period'] and len(pre)+1 == v['prefix']
            exact = canonical(tail)
            if expected is not None:
                assert exact == expected
            expected = exact
        yield (life, key, seed, target, len(batch), first['heavy'], first['light'], first['hit'], len(expected))


def circles():
    seen = set()
    counts, rings = Counter(), Counter()
    for row in read('source.csv'):
        life, key, seed, target, n, h, l, j, period = map(int, row.values())
        a, b = masks(seed)
        s = after_contact(a, b, life, h, l, j, target)
        pre, tail = walk(b, life, target, s)
        assert len(tail) == period and all(i[2][target] for i in pre+tail)
        ring = canonical(tail)
        assert classify(b, life, target, ring)[0] == 'R'
        identifier = life, seed, target, ring
        assert identifier not in seen
        seen.add(identifier)
        counts[life] += n
        rings[life] += 1
        yield (life, key, seed, target), b, ring
    assert counts == {16: 895, 20: 1397} and rings == {16: 16, 20: 33}


if __name__ == '__main__':
    if (ROOT/'../eighth/visit.csv').exists():
        table('source.csv', COLUMNS, source())
    list(circles())
