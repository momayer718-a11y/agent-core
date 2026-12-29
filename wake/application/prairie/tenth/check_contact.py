"""Rebuild contact runs with actual owners and a list of delivered handles."""
from collections import Counter
from audit import check, rotations, table


def rebuild(bits, active):
    n = len(bits)
    owners = [(i+int(a)) % n for i, a in enumerate(bits)]
    fresh = []
    history = {}
    hits, contacts = [], []
    while len(history) < 2_000_000:
        wait = tuple(i for i in fresh if active[i] == '1' and fresh.count(i) == 2)
        key = tuple(owners), frozenset(wait)
        if key in history:
            break
        history[key] = len(hits)
        contacts.append(len(key[1]))
        work = [i for i in range(n) if owners.count(i) == 2 and i not in wait]
        hits.append(work)
        fresh = []
        for i in work:
            owners[i-1] = (i-1) % n
            owners[i] = (i+1) % n
            fresh.extend([owners[i-1], owners[i]])
    else:
        raise RuntimeError('unresolved')
    lag = history[key]
    group = hits[lag:]
    length = len(group)
    gaps = []
    jobs = []
    for station in range(n):
        t = [i for i, action in enumerate(group+group) if station in action]
        check(t, (bits, active))
        jobs.append(len(t)//2)
        gaps.extend(v-u for u, v in zip(t, t[1:]))
    check(len(set(jobs)) == 1, (bits, active))
    k = min(bits.count('1'), bits.count('0'))
    return [lag, length, jobs[0], min(gaps), max(gaps), sum(contacts[lag:]),
            sum(len(v) == k for v in group), group.count([])]


def phase_solution(active, k):
    # Each required 2 precedes every 2 it would force in the reverse order:
    # choose lower priorities last, taking an order ideal of size 3*k-n.
    n = len(active)
    need = 3*k-n
    items = [[] for _ in active]
    for i, a in enumerate(active):
        if a == '1':
            items[i].append((i-1) % n)
        else:
            items[i-1].append(i)
    d = [1]*n
    for _ in range(need):
        i = next(i for i, prereq in enumerate(items)
                 if d[i] == 1 and all(d[h] == 2 for h in prereq))
        d[i] = 2
    check(sum(d) == 3*k, d)
    for i, a in enumerate(active):
        back, front = d[i-1], 3-d[i]
        extra = int(a == '1' and back == front)
        check(min(back, front) == 1+extra, (active, k, d))


def check_contact():
    records = table('contact')
    results = {}
    total = Counter()
    first_miss = None
    for n in range(3, 11):
        masks = {min(rotations(format(a, f'0{n}b'))) for a in range(2**n)}
        check(sum(len(rotations(a)) for a in masks) == 2**n, n)
        baseline = {}
        for active in sorted(masks):
            row = next(records)
            v = active.count('1')
            copies = len(rotations(active))
            check((row['n'], row['active'], row['copies']) == (n, active, copies), active)
            check(len(row['by_start']) == (1 << n)-2, n)
            check(set(row['by_start']) == set(range(len(row['records']))), active)
            if v and v < n:
                for k in range(n//3+1, n//2+1):
                    phase_solution(active, k)
            for x, idx in enumerate(row['by_start'], 1):
                bits = format(x, f'0{n}b')
                k = min(bits.count('1'), bits.count('0'))
                dense = n < 3*k
                key = ('dense' if dense else 'sparse',
                       'plain' if not v else 'all' if v == n else 'mixed')
                out = rebuild(bits, active)
                check(out == row['records'][idx], (bits, active, out))
                lag, p, jobs, low, high, waits, peak, idle = out
                if not v:
                    baseline[bits] = low
                if not v or not dense:
                    check(jobs*n == p*k and not waits, (bits, active))
                elif v == n:
                    check(jobs*2*n == p*(n-k), bits)
                    if not peak and first_miss is None:
                        first_miss = bits
                else:
                    check(jobs*3 == p and low == high == 3, (bits, active))
                check(not v or low >= 3, (bits, active))
                c = results.setdefault(key, Counter())
                c['cases'] += copies
                c['silent'] += copies*(not waits)
                c['removed'] += copies*(low >= 3 and baseline[bits] == 2)
                c['uniform'] += copies*(low == high)
                c['no_peak'] += copies*(not peak)
                c['idle'] += copies*bool(idle)
                total['pairs'] += copies
                total['max_lag'] = max(total['max_lag'], lag)
                total['max_period'] = max(total['max_period'], p)
    check(next(records, None) is None, 'extra contact rows')
    check(first_miss == '001010011', first_miss)
    check(total == Counter(pairs=1394000, max_lag=21, max_period=20), total)
    expected = {
        ('sparse', 'plain'): (802, 802, 0, 134, 0, 0),
        ('sparse', 'mixed'): (517676, 517676, 379844, 136432, 0, 0),
        ('sparse', 'all'): (802, 802, 542, 320, 0, 0),
        ('dense', 'plain'): (1222, 1222, 0, 348, 0, 0),
        ('dense', 'mixed'): (872276, 0, 872276, 872276, 327310, 98),
        ('dense', 'all'): (1222, 0, 1222, 348, 38, 348)}
    for key, r in results.items():
        check(tuple(r[v] for v in ('cases', 'silent', 'removed', 'uniform', 'no_peak', 'idle'))
              == expected[key], (key, r))
    print('contact', dict(total), 'first missed peak', first_miss, flush=True)


if __name__ == '__main__':
    check_contact()
