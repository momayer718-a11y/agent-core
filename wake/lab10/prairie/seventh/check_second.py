"""Check post-transfer rolls from upper sweep phases, then undo cuts cell by cell."""
from collections import Counter, defaultdict
from check_first import ab, cells, mask, records, rollers


def words(m):
    # Backward enumeration of the unspecialized part of the ring.
    def before(t, x):
        if t == 14:
            yield x
        if t >= 16:
            for d in (3, 2):
                phase = (t - d) % m
                if phase != 3:
                    yield from before(t - d, x | (1 << (-phase % m)))
    yield from before(m + 8, (1 << (m - 8)) | (1 << (-10 % m)))


def gap(c, m):
    return max(j-i for i, j in zip(c, c[1:]+(c[0]+m,)))


def drive(m, c, to_s):
    """While the pin is up the two possible upper patterns are fixed."""
    seen = {}
    trail = []
    waits = 0
    for t in range(11, 100_011):
        phase = t % 13
        if all(i not in c for i in (2, 3, 4)):
            return t, 0, waits, 0, None
        if (phase, c) in seen:
            start, then = seen[phase, c]
            wheel = trail[start-11:]
            seed = min(mask(v) for h, v in wheel if h == 6) if not to_s else None
            return -1, t-start, waits, waits-then, seed
        seen[phase, c] = t, waits
        trail.append((phase, c))
        c, _, stop = rollers(c, m, phase in (3, 9 if to_s else 10))
        waits += stop
    raise AssertionError('no closure in drive')


def arm_test(m, a, b, c, action):
    seen = set()
    for t in range(100_001):
        if all(i not in c for i in (2,3,4)):
            return t
        key = a,b,c,(t == 0 and action in ('skip','exempt'))
        if key in seen:
            return -1
        seen.add(key)
        signal = action != 'ban' and (t > 0 or action != 'skip')
        crossing = action != 'cut' and (t > 0 or action != 'exempt')
        c, _, _ = rollers(c, m, b == 3 and crossing)
        a, b, _, _, _ = ab(a, b, signal)
    raise AssertionError('no closure in intervention')


def audit_second():
    arrivals = {}
    possible = iter(records('transfers.csv'))
    score = Counter()
    for m in range(9,45):
        for x in sorted(words(m)):
            r = next(possible)
            assert (int(r['m']),int(r['mask'])) == (m,x)
            score['n'] += 1
            original = cells(x, m)
            delays = tuple(sorted((p+11-int((p+10)%m == 0))%m for p in original))
            assert gap(original,m) == 4 and gap(delays,m) == 3
            # Every shim length is tested against the actual empty times.
            holes = [t for t in range(16) if not any(2 <= (p+t)%m <= 4 for p in original)]
            assert holes == ([15-m] if m <= 15 else []) + [15]
            assert int(r['min_shim']) == max(0,16-m)
            assert int(r['U_gets_S']) == 15
            d, per, waits, rep, seed = drive(m, delays, False)
            assert (d,per,waits,rep) == tuple(int(r[k]) for k in ('dU','period','waits','loop_waits'))
            ds = drive(m, delays, True)[0]
            assert ds == int(r['S_gets_U'])
            if d < 0:
                arrivals[m, x] = seed
                score['keep'] += 1
            score['both'] += d == ds == -1
            score['toS'] += ds == -1
    assert next(possible, None) is None
    assert score == dict(n=37413,keep=2886,both=1837,toS=2552)
    for r in records('pairs.csv'):
        if r['hit3'] == '0' and r['dU'] == '-1':
            m, x = int(r['m']), int(r['mask'])
            c = cells(x,m)
            for t in range(11):
                c, _, _ = rollers(c, m, t in (3,10))
            seed = drive(m,c,False)[4]
            assert seed is not None and arrivals.setdefault((m,x),seed) == seed
    assert arrivals == {(int(r['m']),int(r['mask'])):int(r['seed']) for r in records('entrances.csv')}
    groups = defaultdict(list)
    for r in records('cuts.csv'):
        groups[int(r['m']), int(r['seed'])].append(r)
    assert len(groups) == 269 and sum(map(len,groups.values())) == 9113
    for (m, seed), rows in groups.items():
        cycle = [(cells(int(r['a']),14), int(r['b']), cells(int(r['c']),m)) for r in rows]
        assert seed == min(mask(c) for a,b,c in cycle if ab(a,b,True)[2])
        assert len(cycle) == len(set(cycle))
        for i, (r, (a,b,c)) in enumerate(zip(rows,cycle)):
            assert int(r['j']) == i and gap(c, m) <= 3
            na, nb, use, _, _ = ab(a,b,True)
            nc, _, stop = rollers(c, m, b==3)
            assert (na,nb,nc) == cycle[(i+1)%len(cycle)]
            for action, applicable in [('cut',True),('ban',use),('skip',use),('exempt',stop)]:
                expected = str(arm_test(m,a,b,c,action)) if applicable else ''
                assert r[action] == expected
    print('phase reconstruction and interventions OK', dict(score))
    rollers.cache_clear()


if __name__ == '__main__':
    audit_second()
