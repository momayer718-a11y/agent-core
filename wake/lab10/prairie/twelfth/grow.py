"""Experiment 3. A projecting vane engages a material feed."""
from collections import Counter, deque
from csv import DictReader
from pathlib import Path
from clamp import Clamp, Ports, save, signs, table
from once import grade
from ring import trials

MODES = ('joint', 'slip', 'free')


class Feed:
    def __init__(self, x, mode):
        self.n = len(x)
        self.mode = mode
        self.belt = deque((v, False) for v in signs(x)*2)
        self.ready = True
        self.blocks = 0

    def step(self, vane, lift):
        _, projection = vane
        if lift and self.ready:
            self.ready = False
            self.belt[0] = -self.belt[0][0], True
        extend = projection and (self.mode == 'free' or lift == (self.mode == 'joint'))
        if extend:
            # Insert immediately before the returning vane, copying a plain pitch.
            self.belt.append((-vane[0], False))
            self.belt.extend([self.belt[r] for r in range(self.n-1)])
            self.blocks += 1
        self.belt.append(vane)
        return extend


def run(x, m, d, j, y, mode, trace=None):
    machine = Feed(x, mode)
    c = Clamp(m)
    ports = Ports(x, j, d, [y]*m)
    history = []
    s = last = start = wait = None
    entry = blocks = 0
    for t in range(8192):
        i, k = c.i, len(c.links)
        vane = machine.belt.popleft()
        a, marked = vane
        assert a == ports.base[t % len(x)] * (-1 if marked else 1)
        history.append(a)
        site = ports.read(history, t, i)
        if start is not None:
            if t == start:
                missing = Clamp(m)
                missing.i, missing.links = i, c.links.copy()
                _, lifted = missing.pull(a, 0)
                loss = int(not lifted)
                passed = int(m*len(missing.links)+missing.i > m*d+j)
                assert loss and passed
            _, hold = replacement.pull(a, ports.base[(t-d) % len(x)])
            if not hold:
                wait = t - start
        u, lift = c.pull(a, site)
        assert u == history[t-k] and k <= min(t,d)
        if trace is not None:
            trace.append((t,a,int(marked),i,k,u,site,int(lift),machine.blocks))
        if lift and s is None:
            s = last = t+1
        if machine.step(vane, lift):
            last = t
        if not lift:
            entry, blocks = t+1, machine.blocks
            continue
        if i == j and k == d:
            if mode != 'joint':
                return s, i, k, entry, blocks, 'both', None
            if start is None and t >= max(entry, s+d):
                start = t+1
                replacement = Clamp(m)
                replacement.i = c.i
                replacement.links = c.links.copy()
            if wait is not None:
                return s, i, k, entry, blocks, 'both', (wait, loss, passed)
        if mode == 'slip':
            size = len(machine.belt)
            span = size + (size if i == j else len(y))
            if t+1 >= max(entry, last+d)+span:
                return s, i, k, entry, blocks, grade(i,k,j,d), None
    return s, None, None, None, None, 'cut', None


def source_rows(group):
    with Path(group+'.csv').open() as inp:
        for r in DictReader(inp):
            if r['q'] == '2':
                yield r


def build():
    fields = ['s','port','length','entry','added','outcome']
    cols = [mode+'_'+key for mode in MODES for key in fields]
    rows = {g: [['x','m','d','j','source', *cols,'replace_wait']]
            for g in ('twin','equal')}
    parents = {g: source_rows(g) for g in rows}
    counts, cuts = Counter(), Counter()
    for g, x, m, d, j, q, code, y in trials():
        if g not in rows or q != 2:
            continue
        old = next(parents[g])
        assert [old[f] for f in ('x','m','d','j','source')] == [x,str(m),str(d),str(j),str(code)]
        row = [x, m, d, j, code]
        for mode in MODES:
            *data, wait = run(x, m, d, j, y, mode)
            row.extend(data)
            counts[g,mode,old['outcome'],data[-1]] += 1
            if mode == 'joint':
                delay = wait[0] if wait else None
                if data[-1] == 'both':
                    cuts[g,wait] += 1
        rows[g].append((*row,delay))
    for group in parents.values():
        assert next(group,None) is None
    out = {'grow_'+g+'.csv': table(data) for g,data in rows.items()}
    out['gain.csv'] = table([['group','mode','fixed','new','count'],
                             *[(*k,v) for k,v in sorted(counts.items())]])
    out['cuts.csv'] = table([['group','replace_wait','first_loss','cannot_return','count'],
                             *[(g,*w,v) for (g,w),v in sorted(cuts.items())]])
    return out


if __name__ == '__main__':
    save(build())
