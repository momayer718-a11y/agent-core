"""Recompute events with absolute eligibility windows and a closed survival bound."""
from bisect import bisect_right
from collections import Counter
from independent import read, require


def threshold(k, d, h):
    m = (h-1)//2
    u = 2*(k-1)
    for r in range(k):
        if 1+r+m*r*(r+1)//2 > k-1:
            break
        u += max(0, d-2-2*m*r)
    return u+d+h-1


def recover(n, k, d, h):
    times, expiry = [0], [d+h-1]
    prior = {}
    while len(prior) < 200_000:
        now = times[-1]
        need = now+2
        if len(times) >= k:
            key = tuple(now-v for v in times[-k:])
            if key in prior:
                begin = prior[key]
                length = now-times[begin]
                gaps = [b-a for a, b in zip(times[begin:], times[begin+1:])]
                return [times[k-1], begin-k+1, len(gaps), length, max(gaps),
                        length-sum(max(0, g-h) for g in gaps)]
            prior[key] = len(times)-1
            need = max(need, times[-k]+n)
        # The earliest window that has not expired.
        j = bisect_right(expiry, need-1)
        if j == len(times):
            return [times[k-1], len(times)-k, 0, 1, 0, 0]
        visit = max(need, times[j]+d)
        times.append(visit)
        expiry.append(visit+d+h-1)
    raise RuntimeError('unresolved')


def check_second():
    rows = read('events_a', 'events_b', 'events_c')
    totals, pairs, mult = Counter(), Counter(), Counter()
    for n in range(8, 53):
        row = next(rows)
        require((row['n'], row['late'], row['errors'], row['first']) == (n, 0, 0, None), n)
        groups = iter(row['groups'])
        for k in range(2, n//2+1):
            for d in range(4, n-k+2):
                i, j, codes = next(groups)
                require((i, j, len(codes)) == (k, d, n), (i, j))
                lasts, last = '', None
                losses = 0
                for h, index in enumerate(codes, 1):
                    a = recover(n,k,d,h)
                    require(a == row['catalog'][index], (n,k,d,h,a))
                    cap = threshold(k,d,h)
                    require(cap == a[0]+d+h-1 and (n <= cap) == bool(a[2]), (n,k,d,h))
                    label = ('D' if not a[2] else 'O' if a[3] == a[5]
                             else 'F' if n*a[2] == k*a[3] else 'I')
                    totals['cases'] += 1
                    if last:
                        pairs[lasts+label] += 1
                        lost = bool(last[2]) and not a[2]
                        losses += lost
                        totals['budget_loss'] += lost and k*(h-1) >= n
                        totals['slower'] += bool(a[2]) and last[2]*a[3] > a[2]*last[3]
                        if h == 3 and k == 3:
                            require(lost == (2*d+5 <= n <= 3*d+1), (n,k,d))
                            totals['family'] += lost
                    last, lasts = a, label
                mult[losses] += 1
        require(next(groups, None) is None, n)
    require(next(rows, None) is None, 'trailing event rows')
    require(totals == Counter(cases=602542, family=147, budget_loss=159, slower=159), totals)
    require(pairs == Counter(DD=37100, DF=3142, ID=1353, II=45681, IF=11551,
                             IO=825, FD=478, FI=122, FF=120892, FO=20677,
                             OF=6511, OO=339219), pairs)
    require(mult == Counter({0:13328, 1:1542, 2:87, 3:21, 4:13}), mult)
    print('events', dict(totals), 'pairs', sum(pairs.values()), flush=True)


if __name__ == '__main__':
    check_second()
