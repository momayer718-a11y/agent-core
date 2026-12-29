"""The simultaneous return is an input event. No external control during a run."""
import json


def rotation(x, d, n):
    return ((x << d) & ((1 << n)-1)) | (x >> (n-d))


def scan(n):
    mask = (1 << n)-1
    L = [rotation(x, 1, n) for x in range(mask+1)]
    R = [rotation(x, n-1, n) for x in range(mask+1)]
    ready = [R[x] & ~x for x in range(mask+1)]
    meeting = [L[x] & R[x] for x in range(mask+1)]
    flip = [x ^ L[x] for x in range(mask+1)]
    known = {}

    def step(z, installed):
        x = z & mask
        wait = z >> n
        work = ready[x] & ~wait
        return ((installed & meeting[work]) << n) | (x ^ flip[work])

    def summarize(loop):
        p = len(loop)
        k = min((loop[0] & mask).bit_count(), n-(loop[0] & mask).bit_count())
        fires = [ready[z & mask] & ~(z >> n) for z in loop]
        low, high, quantity = p, 0, None
        for j in range(n):
            t = [a for a, y in enumerate(fires) if y & (1 << j)]
            if quantity is None:
                quantity = len(t)
            if not t or len(t) != quantity:
                raise ValueError(('unequal or stopped', loop))
            g = [v-u for u, v in zip(t, t[1:]+[t[0]+p])]
            low, high = min(low, *g), max(high, *g)
        triggers = sum((z >> n).bit_count() for z in loop)
        peak = sum(x.bit_count() == k for x in fires)
        return p, quantity, low, high, triggers, peak, fires.count(0)

    for installed in range(mask+1):
        cache = {}
        results = []
        for s in range(1, mask):
            seq, pos = [], {}
            z = s
            while z not in cache and z not in pos:
                if len(seq) == 2_000_000:
                    raise RuntimeError('unresolved')
                pos[z] = len(seq)
                seq.append(z)
                z = step(z, installed)
            if z in pos:
                cut = pos[z]
                info = summarize(seq[cut:])
                for entry in seq[cut:]:
                    cache[entry] = (0, info)
                del seq[cut:]
            delay, info = cache[z]
            for entry in reversed(seq):
                delay += 1
                cache[entry] = delay, info
            results.append((delay,)+info)
        base, d = min((rotation(installed, j, n), j) for j in range(n))
        if installed == base:
            known[base] = results
            keys = sorted(set(results))
            codes = {r: i for i, r in enumerate(keys)}
            yield dict(n=n, active=format(installed, f'0{n}b'),
                       copies=len({rotation(installed, j, n) for j in range(n)}),
                       records=keys, by_start=[codes[r] for r in results])
        else:
            for x, r in enumerate(results, 1):
                if r != known[base][rotation(x, d, n)-1]:
                    raise ValueError(('rotation', installed, x))


if __name__ == '__main__':
    for n in range(3, 11):
        for row in scan(n):
            print(json.dumps(row, separators=(',', ':')))
