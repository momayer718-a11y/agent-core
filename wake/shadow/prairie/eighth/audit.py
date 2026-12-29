"""Independent forward graph and backward values in signed moments.

No imports from the three experiments. A node stores mass and the unnormalized
means of truth, orientation and their product. Bit 0 is +1, bit 1 is -1.
"""
from collections import defaultdict
from fractions import Fraction as F
from math import gcd


START = {'0': (2, 0, 0, 1), '1': (2, 0, 0, -1)}
DEN = {t: 4 * 128**(t-1) for t in range(1, 9)}
SCALE = {t: 128**(8-t) for t in range(1, 9)}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def orbit(z):
    # Relabelling either binary variable also relabels the future observations.
    # Only the value table uses this symmetry. Prefixes keep their original signs.
    s, x, d, h = z
    if x == 0 or d == 0:
        h = abs(h)
    elif (x < 0) != (d < 0):
        h = -h
    g = gcd(s, x, d, h)
    return g, (s//g, abs(x)//g, abs(d)//g, h//g)


def risk(z):
    return 4*(z[0] - abs(z[1]))


class Graph:
    def __init__(self, p, k):
        self.a, self.b = 2-p, 8-k
        self.layers = {}
        states = {orbit(z)[1] for z in START.values()}
        for t in range(1, 9):
            links = self.layers[t] = {}
            following = set()
            for z in states:
                s, x, d, h = z
                check(s+h >= abs(x+d) and s-h >= abs(x-d), 'negative weight')
                links[z] = []
                for read in (False, True):
                    fan = []
                    if t < 8:
                        for v in self.children(z, read).values():
                            factor, state = orbit(v)
                            following.add(state)
                            fan.append((factor, state))
                        check(sum(g*u[0] for g, u in fan) == 128*s, 'mass')
                    links[z].append(fan)
            states = following

    def children(self, z, read):
        s, x, d, h = z
        # Condition on a perfect label, or pass all mass to the next beat.
        if read:
            bases = {'0': (s+x, s+x, d+h, d+h), '1': (s-x, x-s, d-h, h-d)}
        else:
            bases = {'-': (2*s, 2*x, 2*d, 2*h)}
        out = {}
        for label, (m, u, v, w) in bases.items():
            if not m:
                continue
            # Unobserved transitions multiply moments by a/2, b/8 and ab/16.
            U, V, W = 16*self.a*u, 4*self.b*v, self.a*self.b*w
            for bit, y in (('0', 1), ('1', -1)):
                out[label+bit] = (32*m+y*W, U+y*(V//2),
                                  V+y*(U//2), 2*W+16*y*m)
        return out

    def price(self, c, mode='best'):
        self.c = c
        self.values = {}
        for t in range(8, 0, -1):
            level = self.values[t] = {}
            for z, fans in self.layers[t].items():
                units = z[0]*SCALE[t]
                options = []
                for read, fan in enumerate(fans):
                    cost = c*units if read else risk(z)*SCALE[t]
                    count = units if read else 0
                    for g, child in fan:
                        v, n, _ = self.values[t+1][child]
                        cost += g*v
                        count += g*n
                    options.append((cost, count))
                gap = options[0][0] - options[1][0]
                select = {'best': gap > 0, 'always': True, 'never': False,
                          'now': risk(z) > c*z[0]}[mode]
                level[z] = (*options[select], gap)
        (loss, reads, gap), = self.values[1].values()
        unit = 2*SCALE[1]
        first = {'best': gap > 0, 'always': True, 'never': False, 'now': c < 4}[mode]
        return F(loss, unit), F(reads, unit), int(first), F(gap, unit)

    def gap(self, t, z):
        g, key = orbit(z)
        return F(g*self.values[t][key][2], SCALE[t]*z[0])

    def prefix(self, history):
        z = START[history[0]]
        seen = True
        for t in range(1, len(history)//2+1):
            edge = history[2*t-1:2*t+1]
            read = edge[0] != '-'
            if read != (self.gap(t, z) > 0):
                seen = False
            z = self.children(z, read)[edge]
        t = (len(history)+1)//2
        s, x, _, _ = z
        return (history, F(s, DEN[t]), int(seen), F(s+x, 2*s),
                F(risk(z), s), self.gap(t, z))

    def tally(self):
        histories = START.copy()
        totals = defaultdict(int)
        count = 0
        conflicts = []
        for t in range(1, 9):
            check(sum(z[0] for z in histories.values()) == DEN[t], 'history mass')
            groups = defaultdict(dict)
            after = {}
            for path, z in sorted(histories.items()):
                gap = self.gap(t, z)
                sign = (gap > 0) - (gap < 0)
                totals[sign] += 1
                key = F(risk(z), z[0])
                groups[key].setdefault(sign, (path, gap))
                if t < 8:
                    for e, v in self.children(z, sign > 0).items():
                        after[path+e] = v
            count += len(groups)
            for r, group in sorted(groups.items()):
                if -1 in group and 1 in group:
                    conflicts.append((t, r, *group[1], *group[-1]))
            histories = after
        witness = conflicts[0] if conflicts else ('',)*6
        return (self.c, sum(totals.values()), count, len(conflicts),
                totals[0], totals[1], totals[-1], *witness)

    def forced(self, rule):
        paths = START.copy()
        cost = F(0)
        for t in range(1, 9):
            check(sum(z[0] for z in paths.values()) == DEN[t], 'rule mass')
            after = {}
            for h, z in paths.items():
                take = rule(t, h, F(risk(z), z[0]))
                cost += F(self.c*z[0] if take else risk(z), DEN[t])
                if t < 8:
                    for e, v in self.children(z, take).items():
                        after[h+e] = v
            paths = after
        return cost


def controls(graph, k):
    def raw(t, h, r):
        return t == 1 or (t == 3 and h[2] == h[4] != h[0])

    def coded(t, h, r):
        return t == 1 or (t == 3 and h[2] == h[0] != h[4])

    return (graph.forced(lambda t, h, r: t == 1),
            graph.forced(lambda t, h, r: False),
            graph.forced(raw), graph.forced(coded if k > 8 else raw))


def match(actual, expected, name):
    row = ','.join(map(str, actual))
    check(row == expected, f'{name} disagreement: {row} vs {expected}')


def audit(data):
    for p in range(3):
        g = Graph(p, 0)
        for c in range(1, 9):
            for j, mode in enumerate(('best', 'now', 'never', 'always')):
                result = g.price(c, mode)
                match((p, c, mode, *result[:3]),
                      data['first'][32*p + 4*(c-1) + j + 1], 'first')
                if p == 1 and mode == 'best':
                    match(g.tally(), data['second'][c], 'second')
    print('Moment graph agrees on 96 strategy rows and all 8 history rows.')
    for k in range(17):
        g = Graph(1, k)
        for j, (c, pair) in enumerate(((4, ('00100-0', '000-101')),
                                        (8, ('001-1', '000-1')))):
            result = g.price(c)
            costs = controls(g, k) if c == 8 else ('',)*4
            match((k, c, *result, *costs), data['drift'][2*k+j+1], 'drift')
            for i, path in enumerate(pair):
                entry = g.prefix(path)
                match((k, c, *entry), data['paths'][4*k+2*j+i+1], 'paths')
                if c == 8:
                    rho = F(8-k, 8)
                    check(entry[1] == (16-rho**2)/256, 'pair mass formula')
                    check(entry[3] == (20-5*rho**2)/(32-2*rho**2), 'pair posterior formula')
    print('Moment graph agrees on 34 drift rows and all 68 conditional prefixes.')
