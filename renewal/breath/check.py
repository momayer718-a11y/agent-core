"""Audit each accepted program with an independent vector evaluator."""
from collections import Counter
from contextlib import closing
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
from loam.check import grid
from . import surface
from .surface import require, dump


@lru_cache(maxsize=4096)
def picks(expr, height):
    v = tuple(surface.select(expr, height))
    other = grid(expr, [(i%10,i//10) for i in range(height*10)])
    require(v==other, 'different vector result')
    return v


def independent(expr, v):
    selected = list(picks(expr, v['height']))
    n = sum(p in v['fruit'] for p in selected)
    return dict(expr=expr, picks=selected, n=n, score=n)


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


def info(row, seq):
    trials = [t['expr'] for t in row['attempts'] if t['kind']=='try']
    end = row['attempts'][-1]['expr'] if row['answer']['mode']=='take' else None
    return {'seq':seq, 'try':trials, 'end':end,
            'see':row['counts']['see'], 'reject':row['counts'].get('reject',0)}
