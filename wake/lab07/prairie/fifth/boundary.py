"""Replay strong events and search the finite path problem."""
import itertools
import json
import random
from collections import Counter
from dune import add, flash, blockers, replacements


def slide(h, i, right=False):
    while True:
        candidates = [j for j in (i-1, i+1) if 0 <= j < len(h)]
        j = min(candidates, key=lambda x: (h[x], -x if right else x))
        if h[j] > h[i]-2:
            h[i] += 1
            return i
        i = j


def beam(h):
    return [z-int(z > 0 and all(5*(h[j]-z) < 3*(i-j) for j in range(i)))
            for i, z in enumerate(h)]


def check(a, b, cut):
    for h in (a,b):
        assert min(h) >= 0
        assert all(abs(h[i]-h[i-1]) <= 2 for i in range(int(cut),len(h)))
    assert all(x-y in (0,1) for x,y in zip(a,b))


def strong(h):
    for t,z in enumerate(h):
        if not z:
            continue
        src = blockers(h,t)
        if len(src) == 1:
            c = src[0]
            d = (t-c)%len(h)
            if d >= 2 and replacements(h,c,t) == []:
                assert (3*d+4)//5 == (3*d+1)//5
                yield c,t


def paired(h, c, t, feed, cut=False, right=False, dark=False):
    n = len(h)
    s = (t+(n-(t-c)%n)//2+1)%n if cut else 0
    a = h[s:] + h[:s]
    b = a.copy()
    c = (c-s)%n
    b[(t-s)%n] -= 1
    fall, sun = (slide,beam) if cut else (add,flash)
    check(a,b,cut)
    first = back = seen = k = 0
    for row in feed:
        for i in row:
            k += 1
            before = a[c]-b[c]
            x,y = (fall(v,(i-s)%n,right=right) for v in (a,b))
            check(a,b,cut)
            if x != y:
                first = first or k
                if not back and c in (x,y):
                    back = k if x == c else -k
                    assert (back < 0) == bool(before)
                    assert back > 0 or seen
        if not dark:
            a,b = sun(a),sun(b)
            check(a,b,cut)
            if a[c] != b[c] and not back and not seen:
                seen = k
    return [first,back,a[c]-b[c],sum(a)-sum(b),seen]


def natural(seed, n=12, m=9, rounds=48):
    r = random.Random(seed)
    feed = [[r.randrange(n) for _ in range(m)] for _ in range(rounds+12)]
    h = [0]*n
    for k in range(rounds):
        for i in feed[k]:
            add(h,i)
        after = flash(h)
        for c,t in strong(h):
            yield [k+1,c,t], after.copy(), feed[k+1:k+13]
        h = after


MODES = [{},dict(right=True),dict(dark=True),dict(cut=True),dict(cut=True,right=True)]


def second(seed):
    return [seed,[[*key,*(paired(h,*key[1:],rows,**mode) for mode in MODES)]
                  for key,h,rows in natural(seed)]]


def open_strong(h):
    def shade(v):
        return [i for i in range(4) if 5*(v[i]-v[4]) >= 3*(4-i)]
    if shade(h) != [1]:
        return False
    v = list(h)
    v[1] -= 1
    if shade(v):
        return False
    for j in (0,2,3,4,5,6):
        v[j] += 1
        if shade(v):
            return False
        v[j] -= 1
    return True


def shortest(right):
    valid = strong_count = 0
    states = {}
    for heights in itertools.product(range(5),repeat=5):
        h = (heights[0],3,*heights[1:3],1,*heights[3:])
        if any(abs(x-y)>2 for x,y in zip(h,h[1:])):
            continue
        valid += 1
        if not open_strong(h):
            continue
        strong_count += 1
        build = [i for j in range(4) for i,z in enumerate(h) if z>j]
        zero = [0]*7
        for i in build:
            assert slide(zero,i,right) == i
        assert tuple(zero) == h
        a = beam(h)
        b = a.copy()
        b[4] -= 1
        check(a,b,True)
        states.setdefault((tuple(a),tuple(b)),[h,build,[]])
    out = [valid,strong_count,len(states),[]]
    total = 0
    for depth in range(1,10):
        if total+7*len(states)>800000:
            break
        total += 7*len(states)
        nxt = {}
        found = 0
        example = None
        for (a,b),(orig,build,path) in states.items():
            for i in range(7):
                u,v = list(a),list(b)
                x,y = slide(u,i,right),slide(v,i,right)
                check(u,v,True)
                if x != y and 1 in (x,y):
                    assert x == 1
                    found += 1
                    if example is None:
                        example = [orig,build,path+[i]]
                else:
                    nxt.setdefault((tuple(u),tuple(v)),[orig,build,path+[i]])
        out[3].append([len(states),7*len(states),len(nxt),found,example])
        states = nxt
        if found:
            break
    return out


def counts(rows):
    events = [(s,*e) for s,ee in rows for e in ee]
    print(len(events),len(set(e[0] for e in events)))
    for j in range(4,9):
        print(j,Counter((e[j][1]>0)-(e[j][1]<0) for e in events),
              Counter(e[j][3] for e in events),
              'within 9',sum(0 < abs(e[j][1]) <= 9 for e in events))
        for sign in [1,-1]:
            print(min(((abs(e[j][1]),e[:4],e[j]) for e in events if sign*e[j][1]>0),default=None))


if __name__ == '__main__':
    for line in open('first.jsonl'):
        seed,_,_,ee = json.loads(line)
        part = [e for e in ee if not e[3]]
        cases = list(natural(seed))
        assert len(part) == len(cases)
        for e,(key,h,feed) in zip(part,cases):
            assert key == e[:3]
            for j in (0,2):
                assert paired(h,*key[1:],feed,**MODES[j])[:4] == e[4+j//2]
    for s in range(52000,52512):
        print(json.dumps(second(s),separators=(',',':')))
    for tie in (False,True):
        print(json.dumps(shortest(tie),separators=(',',':')))
