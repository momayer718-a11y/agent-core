"""Replay terminal replies. Independently check all actions with a keyed lookup."""
from collections import Counter
from contextlib import closing
import re
import json
from pathlib import Path
import sqlite3
from . import surface
from .surface import require, dump


def independent(expr,v):
    require(isinstance(expr,str) and re.fullmatch(r'[a-zA-Z0-9 ]{1,72}',expr),'invalid selection')
    pick=expr.upper().split()
    mode=v['mode']
    require((mode,len(pick)) in {('fixed',1),('code',2),('optional',1),('optional',2)},'length')
    one=set(pick[0])
    require(one<=set(v['letters']) and len(one)==len(pick[0])==5,'invalid group')
    add=len(pick)>1 and (mode!='code' or pick[1]!='NN')
    if add:
        use=set(pick[1])
        require(len(use)==len(pick[1])==2 and use<=set(v['letters'])
                and all(use.isdisjoint(edge) for edge in v['blue']),'invalid connection')
    red,blue=[len(lst)-sum(len(one.intersection(e))==1 for e in lst) for lst in (v['red'],v['blue'])]
    value=int(add)*v['wire']
    return dict(expr=expr,picks=pick,parts=[red,blue,value],score=20+red*v['points']+blue*v['points']+value)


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
