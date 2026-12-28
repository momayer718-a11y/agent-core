"""Exhaustive paired reachability for the two rows. No file access."""
from itertools import product


def run(m, r, T, cross, start, edits):
    """Full labelled replay. Each command is (contact, value)."""
    state = [int(i in start) for i in range(2*m)]
    path = []
    for t in range(T+1):
        for i, value in edits.get(t, ()):
            state[i] = value
        path.append(state[0])
        latch = [int(sum(state[i:i+m]) >= r) for i in (0, m)]
        state = [latch[(i//m) ^ cross] for i in range(2*m)]
    return ''.join(map(str, path))


def basic(m, r, T, cross):
    off, on = [(0, 0)], [(0, 1)]
    tests = dict(normal={}, drop={0: off}, restore={0: off+on},
                 other={0: off+[(m, 1)]}, peer={0: off+[(r, 1)]},
                 block={T: off}, sham={T: [(1, 0)]}, bypass={T: on})
    for t in range(1, T):
        tests[f'off{t}'] = {t: off}
        tests[f'on{t}'] = {t: on}
        tests[f'hold{t}'] = {j: off for j in range(t, T)}
    paths = {k: run(m, r, T, cross, () if k == 'bypass' else range(r), cmd)
             for k, cmd in tests.items()}
    expect = dict(normal='1', drop='0', restore='1', other='0', block='0', sham='1')
    expect.update({f'off{t}': '1' for t in range(1, T)})
    return dict(call=all(paths[k][-1] == v for k, v in expect.items()), paths=paths)


def probe(m, r, T, cut_only):
    # Right before a write, each row is homogeneous. Any row operation
    # induces identity, constant low or constant high on the next vote.
    d = m-r+1
    ops = [(None, ()), (0, ((0, 0),)*d)]
    if not cut_only:
        ops.append((1, ((0, 1),)*r))
    choices = []
    for (a, left), (b, right) in product(ops, repeat=2):
        cmd = [(i, v) for arm, seq in enumerate((left, right))
               for i, (_, v) in enumerate(seq, arm*m)]
        choices.append((a, b, cmd))
    initials = [(1, 0)] if cut_only else list(product(range(2), repeat=2))
    by_budget, witness, transitions = [], None, 0
    for budget in range(m+1):
        states = {(a, b, b, a): ([i*m+j for i, bit in enumerate((a, b))
                                  if bit for j in range(r)], {}) for a, b in initials}
        layers = []
        for t in range(1, T):
            next_states = {}
            for z, (start, edits) in states.items():
                for a, b, cmd in choices:
                    if len(cmd) > budget:
                        continue
                    transitions += 1
                    u, v, w, y = [val if fixed is None else fixed
                                  for val, fixed in zip(z, (a, b, a, b))]
                    next_states.setdefault((u, v, y, w), (start, edits | {t: cmd} if cmd else edits))
            states = next_states
            layers.append(sum(1 << (8*i+4*j+2*k+l) for i, j, k, l in states))
        diff = [s for s in states if s[0] != s[2]]
        by_budget.append(dict(b=budget, layers=layers, different=len(diff)))
        if diff and witness is None:
            start, edits = states[diff[0]]
            paths = [run(m, r, T, c, start, edits) for c in (0, 1)]
            assert paths[0][-1] != paths[1][-1]
            witness = dict(b=budget, start=start, edits=edits, paths=paths)
    return dict(witness=witness, reach=by_budget, transitions=transitions)


def initial():
    rows = []
    for m in range(3, 9):
        for r in range(2, m):
            for T in (2, 4, 6, 8):
                rows.append(dict(m=m, r=r, T=T, direct=basic(m, r, T, 0),
                                 cross=basic(m, r, T, 1), cut=probe(m, r, T, True),
                                 both=probe(m, r, T, False)))
    return rows


def labelled():
    # Independent six-bit simulation: no uniform-row shortcut.
    masks = [7, 56]
    commands = [(63, 0)]+[(63 ^ (1 << i), v << i) for i in range(6) for v in range(2)]
    pair_counts = [0]*4
    table = []
    for c in range(2):
        table.append([sum(int((s & masks[(i//3)^c]).bit_count() >= 2) << i
                          for i in range(6)) for s in range(64)])
    for seed in range(64):
        for seq in product(commands, repeat=3):
            a = b = seed
            for keep, put in seq:
                a = (table[0][a] & keep) | put
                b = (table[1][b] & keep) | put
            pair_counts[2*(table[0][a] & 1)+(table[1][b] & 1)] += 1
    return pair_counts


def collect():
    rows = initial()
    stats = dict(pairs=len(rows), labelled_00_01_10_11=labelled(),
                 false_yes=sum(row['cross']['call'] for row in rows),
                 false_no=sum(not row['direct']['call'] for row in rows),
                 transitions=sum(row[k]['transitions'] for row in rows for k in ('cut', 'both')),
                 basic_runs=sum(len(row[k]['paths']) for row in rows for k in ('direct', 'cross')))
    for k in ('cut', 'both'):
        stats[k+'_failures'] = sum(row[k]['witness']['b'] != row['m']-row['r']+1 for row in rows)
    return dict(summary=stats, rows=rows)
