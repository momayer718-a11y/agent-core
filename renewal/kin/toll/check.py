"""Replay terminal replies. Independently check all actions with a keyed lookup."""
from collections import Counter
from itertools import combinations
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
    allowed=v.get('options',{})
    require(len(pick)==(2 if allowed else 1) and (not allowed or pick[-1] in allowed),'mode')
    one=set(pick[0])
    require(one<=set(v['letters']) and len(one)==len(pick[0])==5,'invalid group')
    rest=set(v['letters'])-one
    if v['task']=='load':
        at=v['letters'].index
        loss=sum(v['matrix'][at(i)][at(j)] for cell in (one,rest) for i,j in combinations(sorted(cell),2))
        gain=0 if len(one & set(v['mark']))==1 else v['premium']
        fee=allowed[pick[-1]][1] if allowed else 0
        return dict(expr=expr,picks=pick,parts=[loss,gain,fee],score=100+gain-loss-fee)
    apart=sum(len(one&set(t))==1 for t in v['contacts'])
    return dict(expr=expr,picks=pick,parts=[4-apart],score=20+(4-apart)*v['points'])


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
