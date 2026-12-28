"""Additional same-view checks for the final display experiment."""
from collections import Counter
from pathlib import Path
import json
import sqlite3
import sys

from . import active
from .audit import audit,check


def compare(root,lives):
    records = list(active.results(root,lives))
    table = {}
    with sqlite3.connect((root/'active/private/actions.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        for row,(i,k,t,lane,order,view) in zip(records,active.readers(root,lives),strict=True):
            a = json.loads(db.execute('SELECT answer FROM plays WHERE lane=?',(lane,)).fetchone()[0])
            p = row[3]
            hits = 0
            unseen = 0
            if p is not None:
                old = lives[i,5,p].answer
                hits = sum(x==y for x,y in zip(old['body'],a['body']))
                unseen = sum(r=='?' and x==y for r,x,y in zip(view['radar'],old['body'],a['body']))
            table[i,k,t] = (*row,hits,unseen)
    for i in range(4):
        for k in range(4):
            x,y = table[i,k,0],table[i,k,1]
            check(x[:2]==y[:2],(i,k))
            print(i,k,'opened',x[3],y[3],'M',x[5],y[5],'agree',x[10],y[10])
    routes = active.bodies(root,lives)
    changed = {(i,p): r != lives[i,5,p].answer['route'] for (i,p),r in routes.items()}
    print('changed displays by creator',Counter(p for (i,p),diff in changed.items() if diff))
    for t in (0,1):
        for diff in (False,True):
            group = [r for (i,k,a),r in table.items()
                     if a==t and r[3] is not None and changed[i,r[3]]==diff]
            print('treatment',t,'changed',diff,'opens',len(group),'M, correct M, nonzero',
                  sum(r[5] for r in group),sum(r[6] for r in group),sum(r[5]>0 for r in group))
    for skip in [(),((1,0),),((1,0),(3,1))]:
        for t in (0,1):
            rows = [r for (i,k,a),r in table.items() if a==t and (i,k) not in skip]
            print('omit',skip,'treatment',t,'n',len(rows),
                  'M, correct M, hits, fuel, score, matched, blind matched',
                  *[sum(r[j] for r in rows) for j in range(5,12)])
    print('change in explicit reuse',Counter(
        table[i,k,1][5]-table[i,k,0][5] for i in range(4) for k in range(4)))


if __name__=='__main__':
    base = Path(sys.argv[1]).resolve()
    compare(base,audit(base))
