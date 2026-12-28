"""Exact integer experiments. Output JSON lines to stdout only."""
import json
import random


def add(h, i, roll=True, right=False):
    n = len(h)
    while roll:
        a, b = i - 1 if i else n-1, (i+1) % n
        j = b if h[b] < h[a] or (right and h[a] == h[b]) else a
        if h[j] > h[i]-2:
            break
        i = j
    h[i] += 1
    return i


def blockers(h, t, p=3, q=5):
    return [(t-d) % len(h) for d in range(1, len(h))
            if q*(h[t-d]-h[t]) >= p*d]


def flash(h, p=3, q=5):
    # Running upstream horizon in units of 1/q. Read a complete previous lap.
    peak = -1
    for z in h:
        peak = max(peak-p, q*z)
    out = []
    for z in h:
        peak -= p
        out.append(z - int(z > 0 and q*z > peak))
        peak = max(peak, q*z)
    return out


def replacements(h, c, t, p=3, q=5):
    v = h.copy()
    v[c] -= 1
    if blockers(v, t, p, q):
        return None
    works = []
    for j in range(len(v)):
        if j != c:
            v[j] += 1
            if blockers(v, t, p, q):
                works.append(j)
            v[j] -= 1
    return works


def follow(after, c, t, future, mode, p=3, q=5, right=False):
    a, b = after.copy(), after.copy()
    b[t] -= 1
    first = back = k = 0
    for inputs in future:
        for i in inputs:
            k += 1
            x = add(a, i, mode != 'fixed', right)
            y = add(b, i, mode != 'fixed', right)
            if x != y:
                if not first:
                    first = k
                if not back and c in (x, y):
                    back = k if c == x else -k
        if mode != 'dark':
            a, b = flash(a, p, q), flash(b, p, q)
    return [first, back, a[c]-b[c], sum(a)-sum(b)]


def survey(seed, n=12, m=9, p=3, q=5, right=False, rounds=48):
    r = random.Random(seed)
    feed = [[r.randrange(n) for _ in range(m)] for _ in range(rounds+12)]
    totals = [0, 0]
    events = []
    h = [0]*n
    for k in range(rounds):
        for i in feed[k]:
            add(h, i, right=right)
        out = flash(h, p, q)
        for t, z in enumerate(h):
            if not z:
                continue
            totals[0] += 1
            if z != out[t]:
                continue
            totals[1] += 1
            sources = blockers(h, t, p, q)
            if len(sources) != 1 or sources[0] == (t-1) % n:
                continue
            c = sources[0]
            swaps = replacements(h, c, t, p, q)
            if swaps is None:
                continue
            traces = [follow(out, c, t, feed[k+1:k+13], mode, p, q, right)
                      for mode in ('light', 'dark', 'fixed')]
            assert traces[2][:2] == [0, 0]
            events.append([k+1, c, t, swaps, *traces])
        h = out
    return [seed, *totals, events]


if __name__ == '__main__':
    for s in range(51000, 51256):
        print(json.dumps(survey(s), separators=(',', ':')))
