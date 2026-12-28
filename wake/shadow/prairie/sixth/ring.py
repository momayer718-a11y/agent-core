"""Ring experiments. A state is a list of n integers, each a group bitset."""
from collections import Counter
from itertools import product


def step(state, q, move, pooled):
    r = 4*q
    full = (1 << (5*q))-1
    if pooled:
        def receive(a, b):
            s = a.bit_count()+b.bit_count()
            if s < r:
                return 0
            if s == r:
                return full ^ (a | b)
            if s == r+1:
                return full ^ (a & b)
            return full
        out = [receive(v, state[i-1]) for i, v in enumerate(state)]
    else:
        send = [0 if v.bit_count() < r else full if v.bit_count() > r else full ^ v
                for v in state]
        out = [v | send[i-1] for i, v in enumerate(send)]
    return out[-1:]+out[:-1] if move else out


def path(initial, q, move, pooled, edits):
    """Pre-write states. A command names a group, positions and a bit."""
    s = initial[:]
    states = [s]
    for t in range(1, 3*len(s)+1):
        pre = step(s, q, move, pooled)
        states.append(pre)
        s = pre[:]
        for i, mask, bit in edits.get(t, ()):
            s[i] = s[i] | mask if bit else s[i] & ~mask
    return states


def normal(n, q):
    return [(1 << (4*q+1))-1]+[0]*(n-1)


def designs(n, q):
    # "fence" cuts the first source, then keeps a barrier at group n-1.
    # "double" cuts both first descendants just once.
    mask = ((1 << q)-1) << 1
    fence = {t: [(0 if t == 1 else n-1, mask, 0)] for t in range(1, 3*n)}
    double = {1: [(0, mask, 0), (1, mask, 0)]}
    mixed = [0]*n
    mixed[-1] = (1 << (2*q))-1
    mixed[0] = ((1 << (2*q+1))-1) << q
    return dict(fence=(normal(n, q), False, fence), double=(normal(n, q), False, double),
                single=(mixed, True, {1: [(n-1, 1, 1)]}))


def xbits(p):
    return ''.join(str(s[0] & 1) for s in p)


def example(n, q):
    material = {}
    for k, (start, pooled, edits) in designs(n, q).items():
        paths = [path(start, q, c, pooled, edits) for c in (0, 1)]
        material[k] = dict(x=list(map(xbits, paths)),
                           cost=max(sum(mask.bit_count() for _, mask, _ in v)
                                    for v in edits.values()))
        if n == 5 and q == 2:
            material[k].update(start=start, edits=edits, paths=paths)
    return material


def survey(n, q, pooled, move):
    r = 4*q
    seed = normal(n, q)
    dropped = seed[:]
    dropped[0] ^= 1
    def replace(i, j):
        s = dropped[:]
        s[i] |= 1 << j
        return s
    starts = dict(normal=seed, drop=dropped, restore=replace(0, 0),
                  other=replace(n//2, 0), peer=replace(0, r+1), empty=[0]*n)
    runs = 0
    def test(s, commands):
        nonlocal runs
        runs += 1
        return xbits(path(s, q, move, pooled, commands))
    baseline = {k: test(s, {}) for k, s in starts.items()}
    # Fixed last-tick interventions act directly on the measurement.
    # A hold through T-1 leaves the pre-write read at T unchanged by
    # any extra commands at or after T. Thus a common prefix suffices.
    series = {}
    for t in range(1, 3*n):
        for name, edits in [('off', {t: [(0, 1, 0)]}), ('on', {t: [(0, 1, 1)]}),
                            ('hold', {u: [(0, 1, 0)] for u in range(t, 3*n)})]:
            series[name, t] = test(seed, edits)
    rows = []
    for T in range(2*n, 3*n+1):
        final = {k: int(v[T]) for k, v in baseline.items()}
        final.update(block=0, sham=final['normal'], bypass=1)
        failed = {k: [t for t in range(1, T) if series[k, t][T] == '0']
                  for k in ('off', 'on', 'hold')}
        call = all(final[k] == v for k, v in dict(normal=1, drop=0, restore=1,
                   other=0, block=0, sham=1).items()) and not failed['off']
        rows.append(dict(T=T, final=final, failed=failed, call=call))
    # The list order inside each group is the actual contact index.
    replacements = [[test(replace(i, j), {})[2*n:] for j in range(5*q)]
                    for i in range(1, n)]
    # Run-length encode adjacent equal tail records, in group-major order.
    rle = []
    for group in replacements:
        for tail in group:
            if rle and rle[-1][1] == tail:
                rle[-1][0] += 1
            else:
                rle.append([1, tail])
    return dict(baseline=baseline, tests=rows, foreign=rle, runs=runs)


def collect():
    rows = []
    summary = Counter()
    for n, q in product(range(5, 17), range(2, 7)):
        example_data = example(n, q)
        row = dict(n=n, q=q, examples=example_data)
        summary['runs'] += 2*len(example_data)
        for k, item in example_data.items():
            a, b = item['x']
            summary[k+'_miss'] += sum(a[T] == b[T] for T in range(2*n, 3*n+1))
        for pooled, rule in enumerate(('separate', 'pooled')):
            pair = [survey(n, q, pooled, c) for c in (0, 1)]
            row[rule] = pair
            summary['runs'] += sum(u['runs'] for u in pair)
            summary[rule+'_pairs'] += n+1
            summary[rule+'_true_miss'] += sum(not v['call'] for v in pair[0]['tests'])
            summary[rule+'_false_yes'] += sum(v['call'] for v in pair[1]['tests'])
            summary[rule+'_foreign_count'] += (n+1)*(n-1)*5*q
            for c, w in enumerate(pair):
                summary[rule+'_foreign_win_'+str(c)] += sum(i*p.count('1') for i, p in w['foreign'])
            summary[rule+'_extra_disagree'] += sum(a != b for a, b in
                                                  zip(pair[0]['tests'], pair[1]['tests']))
            summary[rule+'_return_wrong'] += pair[1]['baseline']['normal'].find('1', 1) != (n+1)//2
        rows.append(row)
    return dict(summary=dict(summary), rows=rows)
