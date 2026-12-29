"""Independent event reconstruction. Store absolute expiry dates and physical velocities.
No imports from the simulation or the scanner. Python 3.14, read only.
"""
import csv
from pathlib import Path
from collections import defaultdict, Counter
from random import Random
from itertools import permutations
from functools import lru_cache

D = Path(__file__).resolve().parent
V = ((1,0),(0,1),(-1,0),(0,-1))
BLANK = (0,)*6


def rows(name):
    with (D/name).open() as f:
        for r in csv.DictReader(f):
            yield {k: int(v) if v.lstrip('-').isdigit() else v for k, v in r.items()}


def indexed(name):
    data = defaultdict(list)
    for r in rows(name):
        data[r['life'],r['ring']].append(r)
    return data


def norm(s):
    t, z, expiry = s
    return t%6, z, tuple(max(0, a-t) for a in expiry)


def stamp(k):
    x, z, q = k
    return x, z, tuple(x+v for v in q)


def signal(s):
    t, z, u = s
    return z//4 == (t+3)%6 and u[t%6] > t


@lru_cache(maxsize=80)
def optics(mask):
    all_moves = []
    for z in range(144):
        y, x = divmod(z//4, 6)
        vx, vy = V[z%4]
        if mask & (1<<(z//4)):
            dx, dy = vy, vx
        else:
            dx, dy = -vy, -vx
        nx = (x+dx)%6
        ny = (y+dy)%6
        edge = (x if dx == 1 else nx) if (dx and y == 0) else -1
        all_moves.append((24*ny+4*nx+V.index((dx,dy)), edge))
    return tuple(all_moves)


class Field:
    def __init__(self, r):
        self.life = r['life']
        self.target = r['target']
        self.key = r['life'], r['ring']
        rnd = Random(r['seed'])
        a = rnd.getrandbits(36)
        rnd.randrange(144)
        b = rnd.getrandbits(36)
        self.paths = optics(b), optics((2**36-1)-b)
        h, s = r['heavy'], (0, r['light'], BLANK)
        z = r['light']
        observed = set()
        while z not in observed:
            assert z//4 not in (self.target, (self.target+1)%6)
            observed.add(z)
            z = self.paths[0][z][0]
        for tick in range(1, r['hit']+1):
            assert signal(s) == (tick == r['hit'])
            if s[0]%6 == self.target:
                assert (s[2][self.target] > s[0]) == signal(s)
            h, k = optics(a)[h]
            before = s
            s = self.advance(s, extra=k)[0]
        assert before[0]%6 == self.target
        for miss, mute, block in [(True,False,-1),(False,True,-1),(False,False,self.target)]:
            branch = self.advance(before, allow=not miss, extra=k, skip=block)[0]
            self.broken(branch, mute, block)
        p, c = self.follow(s)
        assert len(c) == r['period'] and all(self.wet(z) for z in p+c)
        self.old = self.canonical(c)
        assert self.kind(c)[0] == 'R'
        for v in self.old:
            if v[0] == self.target and signal(stamp(v)):
                self.broken(self.advance(stamp(v), allow=False)[0])
                self.broken(stamp(v), block=self.target)

    def wet(self, s):
        return s[0] < s[2][self.target]

    def advance(self, s, allow=True, extra=-1, skip=-1, custom=None, mask=None):
        t, z, u = s
        act = signal(s)
        if mask and mask[t%6] != 'r':
            act = mask[t%6] == '1' and z//4 == (t+3)%6
        nz, e = self.paths[int(act and allow)][z]
        a = list(u)
        if extra >= 0:
            a[extra] = t+1+self.life
        if e == skip:
            e = -1
        if e >= 0:
            duration = custom[1] if custom and e == custom[0] else self.life
            a[e] = max(a[e], t+1+duration)
        return (t+1, nz, tuple(a)), e

    def broken(self, s, mute=False, block=-1):
        for _ in range(32768):
            if not self.wet(s):
                return
            s = self.advance(s, not (mute and s[0]%6 == self.target), skip=block)[0]
        raise AssertionError(self.key)

    @staticmethod
    def canonical(c):
        path = list(map(norm,c))
        j = path.index(min(path))
        return path[j:]+path[:j]

    def follow(self, s, mute=False, gates=None, mask=None):
        path, seen = [], {}
        for j in range(32769):
            index = j%len(gates) if gates else -1
            k = norm(s), index
            if k in seen:
                cut = seen[k]
                return path[:cut], path[cut:]
            seen[k] = j
            path.append(s)
            allow = (not gates or gates[index]) and not (mute and s[0]%6 == self.target)
            s, e = self.advance(s, allow, mask=mask)
            if e == self.target:
                gates = None
        raise AssertionError(('censored', self.key))

    def kind(self, c, mask=None):
        if any(not self.wet(t) for t in c):
            return ('I' if any(map(self.wet,c)) else 'N'), -1
        live = [s for s in c if s[0]%6 == self.target and signal(s)]
        if not live:
            return 'W', -1
        twice = 1
        for s in live:
            p, tail = self.follow(s, mute=True, mask=mask)
            if all(map(self.wet,p+tail)):
                return 'D', -1
            if all(map(self.wet,tail)):
                twice = 0
        return 'R', twice

    def at(self, phase):
        return stamp(self.old[phase%len(self.old)])

    def summarize(self, phase, path, cycle):
        seq = path+cycle*2
        dry = next((i for i, s in enumerate(seq) if not self.wet(s)), -1)
        wet = next((i for i, s in enumerate(seq) if i > dry >= 0 and self.wet(s)), -1)
        last = (max((i for i, s in enumerate(path) if not self.wet(s)), default=-1)+1
                if all(map(self.wet,cycle)) else -1)
        first = -1
        if wet >= 0:
            old = [(s[1]//4, self.old[(j+1)%len(self.old)][1]//4) for j, s in enumerate(self.old)]
            cells = [self.at(phase)[1]//4]+[s[1]//4 for s in seq[:wet+1]]
            first = next((j for j, pair in enumerate(zip(cells,cells[1:])) if pair not in old), -1)
        return dry, wet, last, first

    def event(self, i, mode):
        s, edge = self.advance(self.at(i), allow=mode=='paint',
                               skip=self.target if mode=='paint' else -1)
        p, c = self.follow(s)
        kind, repeat = self.kind(c)
        dry, wet, last, first = self.summarize(i,p,c)
        movable = [k for k in range(6) if k not in (self.target,edge)]
        def rearrange(pattern):
            dates = list(s[2])
            for k, duration in zip(movable, pattern):
                dates[k] = s[0]+duration
            return self.kind(self.follow((*s[:2],tuple(dates)))[1])[0]
        erased = rearrange([0]*len(movable))
        schedule = [signal(self.at(i+1+j)) for j in range(len(self.old))] if edge != self.target else []
        calendar = self.kind(self.follow(s, gates=schedule)[1])[0]
        strict = int(kind == 'R' and first >= 0 and erased in 'NIW' and calendar in 'NIW')
        good = num = 0
        if strict:
            for perm in set(permutations(norm(s)[2][k] for k in movable)):
                num += 1
                good += rearrange(perm) in 'RD'
        return (mode, i, len(self.old), len(p), len(c), dry, wet, last, first,
                int(self.canonical(c) == self.old), kind, repeat, erased, calendar,
                num, good, strict)

    def marks(self, i, wet, heavy, light):
        n = len(self.old)
        for age in range(1, self.life):
            begin = self.at(i-age)
            _, e = self.advance(begin)
            if e in (-1, self.target):
                continue
            uses = 0
            for j in range(1, self.life+1):
                z = self.at(i-age+j)
                uses += int(z[0]%6 == e and signal(z))
                if self.advance(z)[1] == e:
                    break
            s = self.advance(self.at(i), skip=self.target)[0]
            onset = -1
            for t in range(1, wet+1):
                s = self.advance(s)[0]
                if s[1] != self.at(i+t+1)[1]:
                    onset = t
                    break
            tag = i, heavy, light, age, e, uses, onset, wet
            a = begin
            b = begin
            first = None
            for t in range(-age, 1):
                a = self.advance(a, skip=self.target if t == 0 else -1)[0]
                b = self.advance(b, skip=self.target if t == 0 else (e if t == -age else -1))[0]
                if a[1] != b[1]:
                    first = t
                    break
            if first is not None:
                yield (*tag, 0, first, '-', 0, 0)
                continue
            result = self.kind(self.follow(b)[1])[0]
            first = -1
            for t in range(1, self.life+1):
                a = self.advance(a)[0]
                b = self.advance(b)[0]
                if a[1] != b[1]:
                    first = t
                    break
            off = int(first != -1 and not signal(self.at(i+first)))
            special = int(not uses and onset < first <= wet and result in 'NIW')
            yield (*tag, 1, first, result, off, special)


def audit(source, data, tests):
    events = indexed(data)
    checks = indexed(tests) if tests else {}
    circles = nevents = nmarks = 0
    for r in rows(source):
        f = Field(r)
        circles += 1
        expected, expected_marks = [], []
        for i in range(len(f.old)):
            s = f.at(i)
            if f.advance(s)[1] == f.target:
                e = f.event(i, 'paint')
                expected.append(e)
                if e[-1]:
                    expected_marks.extend(f.marks(i, e[6], r['heavy'], r['light']))
            if data != 'test.csv' and s[0] == f.target and signal(s):
                expected.append(f.event(i, 'push'))
        actual = [tuple(v.values())[4:] for v in events.pop(f.key)]
        actual_marks = [tuple(v.values())[4:] for v in checks.pop(f.key, [])]
        assert expected == actual, (f.key, actual, expected)
        assert expected_marks == actual_marks, (f.key, actual_marks, expected_marks)
        nevents += len(actual)
        nmarks += len(actual_marks)
    assert not events and not checks
    print(source, circles, 'cycles', nevents, 'events', nmarks, 'deposits, absolute times OK', flush=True)


if __name__ == '__main__':
    audit('source.csv','events.csv',None)
    audit('scan.csv','fresh.csv','marks.csv')
    audit('board.csv','test.csv','pulse.csv')
