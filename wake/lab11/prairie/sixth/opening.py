"""Shortest free-choice collisions, with both unsigned per-edge logs."""
from pathlib import Path
from counts import graphs


def word(x, n):
    return format(x, f'0{n}b')[::-1]


def possible(t, x):
    # Opposite slopes two apart: the B downhill move on one of these
    # edges must be possible on at least one of the two paths.
    z = word(x, len(t))*2
    return all(t[i] == t[i-2] or z[i+n-1:i+n+1] == ('00' if t[i]=='-' else '11')
               for n in [len(t)] for i in range(n))


def search(f):
    budget = 6000000
    print('n steps initial retained states collisions terrain start end cut0 path0 cut1 path1', file=f)
    for n in range(4, 9):
        trials = []
        for code in range(1, (1 << n)-1):
            t = word(code, n).translate(str.maketrans('01', '+-'))
            if t != min(t[i:]+t[:i] for i in range(n)):
                continue
            gs = graphs(t)
            for x in range(1, (1 << n)-1):
                if possible(t, x):
                    trials.append([t, x, gs[x.bit_count()], {(x, 0, 0): ''}])
        budget -= len(trials)
        for step in range(1, 2*n+1):
            states = hits = 0
            first = None
            for trial in trials:
                t, x, g, layer = trial
                new, seen = {}, {}
                for (y, log, w), path in layer.items():
                    for z, k, d in g[y]:
                        curr = w + (d if k % n == 0 else 0)
                        counters = log + (1 << (5*k))
                        key = z, counters, curr
                        if key in new:
                            continue
                        budget -= 1
                        if budget < 0:
                            print('limit', n, step, states+len(new), file=f)
                            return
                        p = new[key] = path + chr((65 if k < n else 97) + k % n)
                        if (z, counters) in seen:
                            hits += 1
                            if first is None:
                                first = (t, word(x,n), word(z,n), *seen[z,counters], curr, p)
                        seen[z,counters] = curr, p
                trial[3] = new
                states += len(new)
            print(n, step, (2**n-2)**2, len(trials), states, hits, *(first or ['.']*7), file=f, flush=True)
            if hits:
                return


if __name__ == '__main__':
    with Path('open.txt').open('x') as f:
        search(f)
