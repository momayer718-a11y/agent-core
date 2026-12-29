"""The holder of each handle is explicit. Stations are numbered clockwise."""
from itertools import product
from collections import Counter
from functools import cache
import json


def work(state, skip=None):
    n = len(state)
    fire = tuple(i for i in range(n) if state[i-1] == '1' and state[i] == '0' and i != skip)
    new = list(state)
    for i in fire:
        new[i-1], new[i] = '0', '1'
    return ''.join(new), fire


def canonical(word):
    for d in range(1, len(word)+1):
        if len(word) % d == 0 and word[:d]*(len(word)//d) == word:
            return min((word+word)[j:j+d] for j in range(d))


def gaps(word):
    events = [i for i, b in enumerate(word) if b == '1']
    if not events:
        return ()
    return tuple(sorted(y-x for x, y in zip(events, events[1:]+[events[0]+len(word)])))


@cache
def follow(s):
    n = len(s)
    seen = {}
    acts = []
    while s not in seen:
        if len(seen) >= 2_000_000:
            raise RuntimeError('unresolved')
        seen[s] = len(acts)
        s, hit = work(s)
        acts.append(hit)
    tail = seen[s]
    cycle = acts[tail:]
    return tail, len(cycle), tuple(canonical(''.join('1' if j in h else '0' for h in cycle))
                                   for j in range(n))


def correct_rate(a, k, n):
    return a.count('1') * n == len(a) * k


def scan(n):
    batches = [dict(n=n, ones=t, counts=Counter(), modes=set(), first={}, data=[])
               for t in range(n+1)]
    for w in product('01', repeat=n):
        s = ''.join(w)
        t = s.count('1')
        k = min(t, n-t)
        row = batches[t]
        c = row['counts']
        mu, period, old = follow(s)
        row['modes'].add(old[0])
        c['total'] += 1
        c['settled'] += mu == 0
        c['longest'] = max(c['longest'], mu)
        c['stopped'] += all(a == '0' for a in old)
        c['site_diff'] += len(set(old)) != 1
        c['rate_diff'] += any(not correct_rate(a, k, n) for a in old)
        changes = []
        if mu == 0:
            # Waiting everywhere keeps every handle exactly where it was.
            # Add the blank round to each site's stream, then drop its transient.
            after_wait = follow(s)[2]
            c['whole_changed'] += after_wait != old
            for i in work(s)[1]:
                after, _ = work(s, i)
                lag, _, new = follow(after)
                c['pulses'] += 1
                c['after_lag'] = max(c['after_lag'], lag)
                same_speed = all(a.count('1')*len(b) == len(a)*b.count('1')
                                 for a, b in zip(old, new))
                changed = same_speed and old[i] != new[i]
                hidden = changed and gaps(old[i]) == gaps(new[i])
                c['strict'] += changed
                c['same_hist'] += hidden
                c['all_changed'] += changed and all(a != b for a, b in zip(old, new))
                c['changed_speed'] += not same_speed
                changes.append(new[i])
                for key, test in [('strict', changed), ('same_hist', hidden),
                                  ('unchanged', not changed), ('rate', not same_speed)]:
                    if test:
                        row['first'].setdefault(key, [s, i, after, old[i], new[i]])
        row['data'].append([mu, period, old[0], changes])
    for row in batches:
        row['modes'] = sorted(row['modes'])
        yield row
    follow.cache_clear()


if __name__ == '__main__':
    for n in range(3, 15):
        for row in scan(n):
            print(json.dumps(row, separators=(',', ':')))
