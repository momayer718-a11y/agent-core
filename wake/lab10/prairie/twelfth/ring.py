"""Experiment 2. Rotate actual vanes, turn only the next one on the first lift."""
from collections import Counter, deque
from clamp import Clamp, Ports, audit, motifs, save, signs, table
from once import cases, grade


def trials():
    for x, m, d, j in cases():
        n = len(x)
        twin = ''.join(x[(t-d) % n] for t in range(n))
        for q in (1, 2):
            yield 'twin', x, m, d, j, q, '-', twin
    for x in motifs(2, 4):
        sources = list(motifs(1, 2*len(x)-1))
        for d in range(4*len(x)):
            for j in range(2):
                for y in sources:
                    yield 'short', x, 2, d, j, 2, y, y
    for x in motifs(2, 5):
        n = len(x)
        for d in range(4*n):
            for j in range(3):
                for h in range(2*n):
                    y = list(x+x)
                    y[h] = str(1 - int(y[h]))
                    yield 'equal', x, 3, d, j, 2, h, ''.join(y)


def ring(x, m, d, j, q, y, trace=None):
    vanes = deque(signs(x)*q)
    size = len(vanes)
    c = Clamp(m)
    ports = Ports(x, j, d, [y]*m)
    tape = []
    s = None
    entry = 0
    for t in range(2*m*(d+1)*(2*size+2)+2*d+20):
        i, k = c.i, len(c.links)
        a = vanes[0]
        vanes.rotate(-1)
        tape.append(a)
        v = ports.read(tape, t, i)
        u, lift = c.pull(a, v)
        if trace is not None:
            trace.append((t,a,i,k,u,v,int(lift)))
        if lift and s is None:
            s = t + 1
            vanes[0] *= -1
        if not lift:
            entry = t + 1
        assert k <= min(t,d) and tape[t-k] == u
        if s is None or t < s + d or not lift:
            continue
        span = size + (size if i == j else len(y))
        if (i,k) == (j,d) or t+1 >= max(s+d, entry) + span:
            assert audit(ports, tape, s, d) == [(j,d)]
            return s, i, k, entry, grade(i, k, j, d)
    return s, None, None, None, 'cut'


def build():
    heading = ['x','m','d','j','q','source','s','port','length','entry','outcome']
    rows = {key: [heading] for key in ('twin','short0','short1','equal')}
    summary = Counter()
    for group, x, m, d, j, q, code, y in trials():
        result = ring(x, m, d, j, q, y)
        key = 'short'+str(j) if group == 'short' else group
        rows[key].append((x,m,d,j,q,code,*result))
        summary[group,q,d//(len(x)*q),result[-1]] += 1
    out = {name+'.csv': table(data) for name,data in rows.items()}
    out['ring.csv'] = table([['group','q','lag_in_turns','outcome','count'],
                             *[(*k,v) for k,v in sorted(summary.items())]])
    return out


if __name__ == '__main__':
    save(build())
