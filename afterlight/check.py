"""Replay terminal replies. Independently check all actions with a backwards affine composition."""
from collections import Counter
from contextlib import closing
import re
import json
from pathlib import Path
import sqlite3
from . import surface
from .surface import require, dump


def affine(word):
    # Compose the affine maps backwards, separately from the instrument.
    require(isinstance(word,str) and re.fullmatch(r'[oaehsvwiu]{1,48}',word),'illegal breath')
    scale=1
    shift=0
    for glyph in reversed(word):
        if glyph in 'iuvw':
            shift+=scale*{'i':1,'u':-1,'v':5,'w':100}[glyph]
        elif glyph=='s':
            shift+=scale*881
            scale=-scale
        else:
            scale*={'a':10,'o':2,'e':3,'h':7}[glyph]
    return scale%882,shift%882


def independent(expr,v):
    _,t=affine(expr)
    return dict(expr=expr,picks=[expr],parts=[t],score=v['dust'][t])


def inspect(dbpath, name, expected=None, details=False):
    with closing(sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro', uri=True)) as db:
        header, = db.execute('select name,view,answer,n from visit')
        key, data, answer, n = header
        require(key == name, 'wrong gate')
        if answer is None:
            return None, n
        log = db.execute('select seq,args,kind,msg from ops order by seq').fetchall()
    require(n == len(log) and n and json.loads(log[0][1]) == ['haze'], 'bad history')
    v = json.loads(data)
    if expected is not None:
        require(v == expected and data == dump(expected), 'unmatched ground')
    done = None
    attempts = []
    ops = []
    counts = Counter()
    for j, (seq, raw, kind, response) in enumerate(log, 1):
        args = json.loads(raw)
        require(j == seq and not done and (j <= 12 or args[:1] == ['fade']), 'bad order')
        k, reply, done = surface.step(v, args)
        require(k == kind and response == reply and dump(args) == raw, 'panel reply drift')
        counts[k] += 1
        ops.append((args, response, kind))
        if kind in ('try', 'take'):
            computed = independent(' '.join(args[1:]), v)
            if kind == 'take':
                require(dict(mode='take', **{a:computed[a] for a in ('picks','parts','score')}) == done,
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
