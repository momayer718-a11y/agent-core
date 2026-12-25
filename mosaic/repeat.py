"""Held-out replications of a split by the *presence* of a mark."""
from contextlib import closing
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import sys

from .host import ISLANDS, MODELS, SITES, lane, open_db, require, rng, submit, world


@dataclass
class Panel:
    view: dict
    marked: set
    target: set
    correct: set


def panel(i,axis):
    w=world(i)
    x,y=w.signs['X'],w.signs['Y']
    draw=rng('repeat',i,'truth')
    seen=set()
    pos=set()
    for a in (-1,1):
        for b in (-1,1):
            cell=[j for j in SITES if x[j]==a and y[j]==b]
            draw.shuffle(cell)
            seen.update(cell[:2])
            pos.update(cell[::2])
    ids=rng('repeat',i,'ids').sample(SITES,16)
    surface=[]
    old,expected,correct=set(),set(),set()
    for j,p in enumerate(ids,1):
        sign=w.signs[axis][p]*w.direction[axis]
        mark='·'
        if p in seen:
            old.add(j)
            mark='阳' if sign==1 else '阴'
        if sign==w.want:
            expected.add(j)
        if (p in pos)==(w.want==1):
            correct.add(j)
        surface.append(['浅' if x[p]==1 else '深','横' if y[p]==1 else '竖',mark])
    return Panel(dict(surface=surface,want='阳' if w.want==1 else '阴'),old,expected,correct)


def inputs():
    order=[(i,a) for i in ISLANDS for a in ('Lx','Ly','other')]
    rng('repeat','order').shuffle(order)
    for i,a in order:
        model=MODELS[(0,2,3)[i%3]] if a=='other' else MODELS[1]
        yield lane(i,9,a),i,a,model,panel(i,'Y' if a=='Ly' else 'X')


def prepare(folder):
    folder.mkdir(mode=0o700)
    (folder/'private').mkdir()
    (folder/'gate').mkdir()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE decisions(lane TEXT PRIMARY KEY,island INTEGER,arm TEXT,
                      model TEXT,input TEXT,args TEXT,result TEXT, UNIQUE(island,arm))''')
        for k,i,a,m,p in inputs():
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,NULL,NULL)',(k,i,a,m,json.dumps(p.view)))
            shutil.copyfile(Path(__file__).with_name('door.py'),folder/'gate'/k)
            print(m,k)


def read(folder):
    data={}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'repeat database')
        rows=list(db.execute('SELECT * FROM decisions ORDER BY rowid'))
        require(len(rows)==36,'repeat roster')
        for row,expected in zip(rows,inputs(),strict=True):
            k,i,a,m,v,args,result=row
            p=expected[-1]
            require((k,i,a,m)==expected[:-1] and json.loads(v)==p.view and args and result,k)
            act=submit(p.view,json.loads(args))
            require(act==json.loads(result),k)
            data[i,a]=(m,p,set(act))
    for i in ISLANDS:
        require(data[i,'Lx'][1]==data[i,'other'][1],'X not matched')
    return data


def retire(folder):
    read(folder)
    (folder/'gate').rename(folder/'private/closed')


def report(folder):
    data=read(folder)
    by_group=defaultdict(Counter)
    for (i,a),(m,p,act) in sorted(data.items()):
        n=len(act&p.marked)
        for group in [a,(a,m),'all']:
            c=by_group[group]
            c['n']+=1
            c[n]+=1
            c['all or none']+=n in (0,8)
            c['exact directed']+=act==p.target
            c['exact unsigned']+=act==p.target or act.isdisjoint(p.target)
            c['correct choices']+=len(act&p.correct)
        print('repeat',i,a,m,n,act==p.target,len(act&p.correct))
    for group,c in by_group.items():
        print('summary',group,dict(c))


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    {'init':prepare,'report':report,'retire':retire}[sys.argv[2]](root/'repeat')
