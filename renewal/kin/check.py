"""Replay terminal replies. Independently check all actions with adjacency sets."""
from collections import Counter
from contextlib import closing
import re
import json
from pathlib import Path
import sqlite3
from . import surface
from .surface import require, dump


def independent(expr, v):
    require(isinstance(expr,str) and re.fullmatch(r'[a-zA-Z0-9 ]{1,72}',expr),'bad submission')
    parts = expr.upper().split()
    t = v['task']
    if t=='dock':
        require(len(parts)==2 and parts[0] in ('L','R') and sorted(parts[1])==list('12345678'),
                'wrong assignment')
        a = dict(zip('JKLMNPQR',parts[1],strict=True))
        graph = [(a[i],a[j]) for i,j in v['cable']]
        wishes = v[parts[0]]
        picks = parts
    else:
        picks = sorted(''.join(sorted(x)) for x in parts)
        require(all(len(x)==len(set(x))==2 for x in picks) and len(set(picks))==len(picks),'not simple')
        if t=='net':
            require(len(picks)==7 and set(''.join(picks))<=set('ABCDEFGH') and
                    all(''.join(picks).count(i)<=3 for i in 'ABCDEFGH'),'infeasible')
            graph = picks
            wishes = v['edges']
        else:
            require(len(picks)==2 and not set(picks)&set(v['edges']) and
                    set(''.join(picks))==set(v['left']+v['right']) and
                    all(len(set(p)&set(v['right']))==1 for p in picks),'bad matching')
            graph = v['edges']
    adj = {}
    for u,l in graph:
        adj.setdefault(u,set()).add(l)
        adj.setdefault(l,set()).add(u)
    def count(i,j):
        return len(adj.get(i,set()) & adj.get(j,set()))
    if t in ('net','dock'):
        direct = [j in adj.get(i,set()) for i,j in wishes]
        via = sum(not ok and count(i,j)>0 for (i,j),ok in zip(wishes,direct))
        stats = [sum(direct),via]
        score = 2*stats[0]+stats[1]
    else:
        stats = [] if t=='flat' else [count(i,j) for i,j in picks]
        score = 14-sum(stats) if t=='far' else 2+sum(stats)
    return dict(expr=expr,picks=picks,parts=stats,score=score)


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
