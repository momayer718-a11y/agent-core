"""Second evaluator and independent reconstruction of the ecological interventions."""
import ast
from collections import Counter
from contextlib import closing
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
from commons.panel import Grid
from . import world, surface
from .surface import require, dump


def initial(case):
    s = case['seed']
    if s % 8 < 4:
        return list(range(100))
    return sorted(world.rng('soil', s).sample(range(100), 18))


def rebuild(case, opened=()):
    s, g, arm = case['seed'], case['gen'], case['arm']
    if arm in 'FR':
        crop = initial(case)
    else:
        order = world.rng('weather', s, g).sample(range(100), 100)
        inside, outside = [], []
        for p in order:
            (inside if p in opened else outside).append(p)
        crop = sorted({'P': inside+outside, 'D': outside+inside, 'S': order}[arm][:18])
    return dict(fruit=crop, cost=(s//8 + s%4 + g) % 2)


def grid(expr, coords):
    # No Python eval. The vector engine was developed before this experiment.
    node = ast.parse(expr.strip(), mode='eval').body
    xs, ys = zip(*coords, strict=True)
    view = dict(span=len(xs), count=1, columns=dict(x=list(xs), y=list(ys)))
    values = Grid(view, {}).ev(node)
    return tuple(i for i, v in enumerate(values) if v)


@lru_cache(maxsize=4096)
def exact(expr):
    return grid(expr, [(i % 10, i//10) for i in range(100)])


@lru_cache(maxsize=4096)
def expanded(expr):
    try:
        return grid(expr, [(x, y) for y in range(-5, 15) for x in range(-5, 15)])
    except (ValueError, ArithmeticError, RecursionError):
        return None


def independent(expr, v):
    # Validate the whitelist before deriving anything for publication.
    selected = surface.select(expr)
    picks = list(exact(expr))
    require(selected == picks, 'different evaluator choices')
    fruit = sum(i in v['fruit'] for i in picks)
    score = sum((10 if i in v['fruit'] else -1) if v['cost'] else
                int(i in v['fruit']) for i in picks)
    return dict(expr=expr, picks=picks, n=fruit, score=score)


def inspect(dbpath, name, expected=None, details=False):
    with closing(sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro', uri=True)) as db:
        header, = db.execute('select name,view,answer,n from visit')
        key, data, answer, n = header
        require(key == name, 'wrong gate')
        if answer is None:
            return None, n
        log = db.execute('select seq,args,kind,msg from ops order by seq').fetchall()
    require(n == len(log) and n and json.loads(log[0][1]) == ['see'], 'bad history')
    v = json.loads(data)
    if expected is not None:
        require(v == expected and data == dump(expected), 'unmatched ground')
    done = None
    attempts = []
    ops = []
    counts = Counter()
    for j, (seq, raw, kind, response) in enumerate(log, 1):
        args = json.loads(raw)
        require(j == seq and not done and (j <= 12 or args[:1] == ['end']), 'bad order')
        k, reply, done = surface.step(v, args)
        require(k == kind and response == reply and dump(args) == raw, 'panel reply drift')
        counts[k] += 1
        ops.append((args, response, kind))
        if kind in ('try', 'take'):
            computed = independent(' '.join(args[1:]), v)
            if kind == 'take':
                require(dict(mode='take', **{a:computed[a] for a in ('picks','n','score')}) == done,
                        'inconsistent opening')
            attempts.append(dict(seq=seq, kind=kind, **computed))
    require(done and dump(done) == answer, 'wrong final receipt')
    result = dict(view=v, answer=done, counts=dict(counts), attempts=attempts)
    if details:
        result.update(ops=ops)
    return result, n


def compare(a, b):
    if not (a and b):
        return dict(same=False, literal=False, ast=False, extended=None)
    t = lambda v: ast.dump(ast.parse(v.strip(), mode='eval'))
    m, n = expanded(a), expanded(b)
    return dict(same=bool(exact(a)) and exact(a)==exact(b), literal=a==b, ast=t(a)==t(b),
                extended=None if m is None or n is None else m==n)


def last(row):
    return row['attempts'][-1]['expr'] if row['answer']['mode']=='take' else None


def attempted(row, target):
    return bool(target) and any(t['picks'] == target for t in row['attempts'])


def correlation(a, b):
    x, y, z = len(a), len(b), len(set(a)&set(b))
    return (100*z-x*y)/(x*y*(100-x)*(100-y))**.5 if 0<x<100 and 0<y<100 else 0.0
