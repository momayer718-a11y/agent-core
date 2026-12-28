"""Experiment host. Internal addresses and true states never enter the agent view."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import os
import random
import shutil
import sqlite3
import sys

from .door import submit

MODELS=('5.6-luna','6-luna','6-sol','6-astra')
ARMS='XYTNB'
ISLANDS=range(12)
SITES=range(16)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def rng(*parts):
    return random.Random('mosaic-v1|'+'|'.join(map(str,parts)))


def lane(i,g,arm):
    return 'm'+hashlib.sha256(f'mosaic-v1/{i}/{g}/{arm}'.encode()).hexdigest()[:6]


def addresses(i,g):
    # Visible number minus one indexes this list of private sites.
    return rng(i,g,'addresses').sample(SITES,16)


@dataclass
class Land:
    signs: dict
    want: int
    same: bool
    direction: dict


def world(i):
    r=rng(i,'land')
    x=[1 if j%8<4 else -1 for j in SITES]
    y=[1 if j%4<2 else -1 for j in SITES]
    t=[]
    n=[]
    for _ in range(2):
        reverse=r.sample(range(4),2)
        for pair in range(4):
            first=r.choice([-1,1])
            t.extend([first,-first])
            sign=-1 if pair in reverse else 1
            n.extend([first*sign,-first*sign])
    # Each block of four islands contains each target combination once.
    block,pos=divmod(i,4)
    rule=pos ^ block
    orientation=(0,2,3,1)[pos] ^ (0,3,1)[block]
    direction={'X':1-2*(orientation&1),'Y':1-2*(orientation>>1),'T':1,'N':1}
    return Land(dict(X=x,Y=y,T=t,N=n),1-2*(rule&1),bool(rule>>1),direction)


def cycle(seq):
    return list(zip(seq,seq[1:]+seq[:1]))


def render(i,g,arm,prior=None):
    land=world(i)
    ids=addresses(i,g)
    if g==0:
        rows=[]
        for p in ids:
            mark='·'
            if p<8 and arm!='B':
                mark='阳' if land.signs[arm][p]*land.direction[arm]==1 else '阴'
            rows.append(['浅' if land.signs['X'][p]==1 else '深',
                         '横' if land.signs['Y'][p]==1 else '竖',mark])
        return dict(surface=rows,want='阳' if land.want==1 else '阴')
    if g==1:
        require(prior and len(set(prior))==len(prior)==8,'footprint')
        return dict(ash=[j for j,p in enumerate(ids,1) if p in prior],
                    want='相同' if land.same else '不同')
    require(g==2 and prior and sorted(prior)==list(SITES),'cycle')
    links=[[] for _ in ids]
    for u,v in cycle(prior):
        a,b=ids.index(u),ids.index(v)
        links[a].append(b+1)
        links[b].append(a+1)
    return dict(links=[sorted(row) for row in links])


def order(g):
    keys=[(i,a) for i in ISLANDS for a in ARMS]
    rng(g,'order').shuffle(keys)
    return keys


def open_db(root, write=False):
    p=root/'private/live.sqlite'
    return sqlite3.connect(p if write else p.as_uri()+'?mode=ro',uri=not write,timeout=15)


def prepare(root,g):
    require(g in range(3),'stage')
    past=audit(root,g) if g else {}
    rows=[]
    for i,arm in order(g):
        k=lane(i,g,arm)
        v=render(i,g,arm,past.get((i,g-1,arm)))
        rows.append((k,i,g,arm,MODELS[(i+g)%4],json.dumps(v)))
    require(len(set(r[0] for r in rows))==60,'ids')
    with closing(open_db(root,True)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS decisions(
           lane TEXT PRIMARY KEY, island INTEGER, gen INTEGER, arm TEXT,
           model TEXT,input TEXT,args TEXT,result TEXT,UNIQUE(island,gen,arm))''')
        db.executemany('INSERT INTO decisions(lane,island,gen,arm,model,input) VALUES(?,?,?,?,?,?)',rows)
    for k,i,g,arm,model,v in rows:
        shutil.copyfile(Path(__file__).with_name('door.py'),root/'gate'/k)
        print(model,k)


def status(root,g):
    with closing(open_db(root)) as db:
        rows=db.execute('SELECT model,lane,result FROM decisions WHERE gen=? ORDER BY rowid',(g,)).fetchall()
    print('sealed',sum(bool(r[2]) for r in rows),'of',len(rows))
    print(' '.join(f'{m}/{k}' for m,k,a in rows if not a))


def audit(root,gens=3):
    prior={}
    with closing(open_db(root)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database')
        for g in range(gens):
            rows=db.execute('SELECT lane,island,arm,model,input,args,result FROM decisions WHERE gen=? ORDER BY rowid',(g,)).fetchall()
            require([(r[1],r[2]) for r in rows]==order(g),'roster')
            for k,i,arm,m,v,args,result in rows:
                require(k==lane(i,g,arm) and m==MODELS[(i+g)%4],k)
                expected=render(i,g,arm,prior.get((i,g-1,arm)))
                require(json.loads(v)==expected and result and args,(k,'view or unfinished'))
                action=submit(expected,json.loads(args))
                require(json.loads(result)==action,(k,'invalid replay'))
                ids=addresses(i,g)
                prior[i,g,arm]=[ids[j-1] for j in action]
    return prior


def retire(root,g):
    audit(root,g+1)
    dst=root/'private'/f'closed-{g}'
    dst.mkdir()
    for i,a in order(g):
        src=root/'gate'/lane(i,g,a)
        require(src.read_bytes()==Path(__file__).with_name('door.py').read_bytes(),'entry')
        src.rename(dst/src.name)
    print('retired',g)


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    {'init':prepare,'status':status,'retire':retire}[sys.argv[2]](root,int(sys.argv[3]))
