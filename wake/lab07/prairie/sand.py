"""Run with discover, hold, or check. All outputs are synthetic."""
import json
import sys
from pathlib import Path
from random import Random

root = Path(__file__).resolve().parent
cols = range(9)


def walk(h, x, stop):
    for y in range(1, stop+1):
        x = min((x, (x-1)%9, (x+1)%9), key=h[y].__getitem__)
    return x


def field(base, grains):
    h = [r[:] for r in base]
    for x, y in grains:
        h[y][x] += 1
    assert sum(map(sum, h)) == sum(map(sum, base)) + len(grains)
    return h


def drop(base, starts):
    h = field(base, [])
    out = []
    for x, y in starts:
        j = walk(h, x, y)
        out.append((j, y))
        h[y][j] += 1
    return out


def run(seed):
    rng = Random(seed)
    base = [[rng.randrange(8) for _ in cols] for _ in cols]
    a, b = [[(rng.randrange(9), rng.randint(1, 7)) for _ in range(24)] for _ in range(2)]
    early = drop(base, a)
    late = drop(field(base, early), b)
    cases = dict(empty=[], first=early, final=early+late, remove=late)
    for name, delta in [('left', -4), ('right', 4)]:
        moved = [((x+delta)%9, y) for x, y in early]
        cases[name] = moved+late
        cases[name+'Replay'] = moved+drop(field(base, moved), b)
    paths = {}
    for key, grains in cases.items():
        h = field(base, grains)
        paths[key] = [walk(h, x, 8) for x in cols]
    return dict(seed=seed, early=early, late=late, exits=paths)


def batch(start):
    return ''.join(json.dumps(run(i), separators=(',', ':'))+'\n' for i in range(start, start+100))


if __name__ == '__main__':
    mode, = sys.argv[1:]
    assert mode in ('discover', 'hold', 'check')
    for name, seed in [('discover', 7000), ('hold', 7100)]:
        path = root/(name+'.jsonl')
        if mode == name:
            with path.open('x') as f:
                f.write(batch(seed))
            break
        assert path.read_text() == batch(seed)
