"""Uniform half-life, represented by a finite register for dyadic thresholds."""
from collections import Counter

from tracks import Tracks, bill, table, representatives, time, effect


class Fading(Tracks):
    def __init__(self, n, m, k):
        super().__init__(n, m)
        self.L = m+1
        self.k = k
        self.empty = (0,)*(self.L+5)
        self.visible = {}
        self.initial = (1,)+(0,)*m+(1,)+(0,)*4

    def graph(self, state):
        if state in self.visible:
            return self.visible[state]
        L = self.L
        g = 0
        for layer in state[:L]:
            g |= layer
        if self.k < 16:
            # Only marks exactly L days old need the preceding four bits.
            x = -1
            for i in (4, 3, 2, 1):
                if self.k & (1 << (4-i)):
                    x &= state[L+i]
                else:
                    x |= state[L+i]
            g |= x & state[L]
        self.prepare(g)
        self.visible[state] = g
        return g

    def connected(self, state):
        return self.reach[self.graph(state)]

    def step(self, state, job):
        route, cost = self.paths[self.graph(state)][job]
        return (route,)+state[:-1], route, cost

    def classify(self, p, f):
        before = self.run(self.initial, p)[0]
        post = self.step(before, 0)[0]
        if self.connected(post) & 1:
            return 'unbroken', None
        a, x = self.run(post, f)
        if not self.connected(a) & 1:
            return 'unrecovered', None
        if self.connected(self.run(self.empty, f)[0]) & 1:
            return 'fresh_enough', None
        b, y = self.run(self.step(before, 1)[0], f)
        masked = self.graph(b) & ~1
        self.prepare(masked)
        assert not self.reach[masked] & 1
        c, u = self.run(a, (1,)+p)
        d, v = self.run(b, (1,)+p)
        assert u[0][2] > v[0][2] == 1
        if not all(i[1:] == j[1:] for i, j in zip(u[1:], v[1:])):
            return 'different_trips', None
        if not all(self.connected(i[0]) == self.connected(j[0]) for i, j in zip(u, v)):
            return 'different_access', None
        assert self.graph(c) != self.graph(d)
        a0, b0 = self.step(c, 0)[0], self.step(d, 0)[0]
        a2, b2 = self.window(a0, f), self.window(b0, f)
        ac, bc = ([self.connected(rec[0]) for rec in log] for log in (a2, b2))
        ta, tb = time(ac), time(bc)
        loss = sum((j & ~i & ~1).bit_count() for i, j in zip(ac, bc))
        gain = sum((i & ~j & ~1).bit_count() for i, j in zip(ac, bc))
        L = self.L
        assert a0[:L] == b0[:L]
        xa = self.tau(a0[:L+1]+(0,)*4, f)
        xb = self.tau(b0[:L+1]+(0,)*4, f)
        common = self.tau(a0[:L]+(0,)*5, f)
        record = (ta, tb, xa, xb, common, loss, gain, *bill(x, y), *bill(u[:1], v[:1]),
                  *bill(u[1:], v[1:]), *bill(a2[1:], b2[1:]))
        return 'matched', record

    def window(self, after, word):
        return [(after, 0, 0)]+self.run(after, word)[1]

    def tau(self, after, word):
        return time([self.connected(z[0]) for z in self.window(after, word)])


DETAIL = ('experienced,control,drop_old_e,drop_old_c,drop_return_both,loss_days,gain_days,'
          'first_more,first_less,return_more,return_less,routine_more,routine_less,'
          'second_more,second_less')


def sweep(n, m, k):
    world = Fading(n, m, k)
    counts, joint, expenses, examples = Counter(), Counter(), {}, {}
    for word, mult in representatives(world, 2*m):
        p, f = word[:m], word[m:]
        label, record = world.classify(p, f)
        counts[label] += mult
        if len(world.visible) > 150000:
            world.visible.clear()
        if not record:
            continue
        a, b, x, y, z = record[:5]
        desc = effect(a, b)
        counts[desc] += mult
        counts['protected'] += mult*(a == 0 < b)
        counts['lost'] += mult*(b == 0 < a)
        joint[a, b, x, y, z] += mult
        values = expenses.setdefault(desc, [0]*12)
        for i, v in enumerate((record[5] > 0, record[6] > 0, *record[5:])):
            values[i] += mult*v
        flags = [desc]
        if a == 0 < b:
            flags.append('protected')
        if b == 0 < a:
            flags.append('lost')
        if effect(x, y) != desc:
            flags.append(desc+'_changed')
        for flag in flags:
            if flag not in examples:
                examples[flag] = (world.show(p), world.show(f), *record)
    idx = n, m, k
    total = len(world.jobs)**(2*m)
    base = [counts[key] for key in ('unbroken','unrecovered','fresh_enough',
                                    'different_trips','different_access','matched')]
    assert sum(base) == total
    summary = (*idx, total, *base, *(counts[key] for key in ('better','equal','worse',
                                                             'protected','lost')))
    return (summary, [(*idx, *r, v) for r, v in sorted(joint.items())],
            [(*idx, label, counts[label], *v) for label, v in sorted(expenses.items())],
            [(*idx, tag, *v) for tag, v in sorted(examples.items())])


def fade_tables():
    totals, windows, costs, cases = [], [], [], []
    for n in (4, 5, 6):
        for m in (2, 3):
            for k in range(3, 17):
                a, b, c, d = sweep(n, m, k)
                totals.append(a)
                windows.extend(b)
                costs.extend(c)
                cases.extend(d)
    return {
        'fade.csv': table('n,m,k,total,unbroken,unrecovered,fresh_enough,different_trips,'
                          'different_access,matched,better,equal,worse,protected,lost', totals),
        'remove.csv': table('n,m,k,'+','.join(DETAIL.split(',')[:5])+',cases', windows),
        'bills.csv': table('n,m,k,effect,cases,loss_cases,gain_cases,'+
                           ','.join(DETAIL.split(',')[5:]), costs),
        'fade_examples.csv': table('n,m,k,event,P,F,'+DETAIL, cases)}


if __name__ == '__main__':
    print(fade_tables()['fade.csv'])
