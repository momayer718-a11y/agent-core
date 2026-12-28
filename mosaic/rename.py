"""Test just the single observed inversion against balanced number reassignments."""
from collections import Counter, defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import sys

from . import fog,tide
from .host import MODELS, SITES, audit, lane, open_db, require, rng, submit
from .measure import marks, raw, fit

ORIGIN=5
SEEDS=range(12)


def check_event(parents,data):
    c=tide.coast(ORIGIN,parents)
    require(c.fallback=='y','changed local truth')
    goal=[v*c.want for v in c.truth['y']]
    require([raw(marks(data[ORIGIN,3,a]),goal,SITES) for a in 'uy']==[0,16],'inversion')
    return c


def ids(seed,data):
    q=rng('rename',seed)
    gaps=set(data[ORIGIN,3,'u'])
    for _ in range(10000):
        seq=q.sample(SITES,16)
        if len(gaps.intersection(seq[:8]))==len(gaps.intersection(seq[::2]))==4:
            return seq
    raise ValueError('no balanced numbering found')


def inputs(parents,data):
    c=check_event(parents,data)
    order=[(n,a) for n in SEEDS for a in 'uy']
    rng('rename','order').shuffle(order)
    for n,a in order:
        gaps=set(data[ORIGIN,3,a])
        table=[['·' if p in gaps else c.echo[p]] for p in ids(n,data)]
        yield lane(n,6,a),n,a,MODELS[n%4],dict(table=table)


def prepare(folder,parents,data):
    folder.mkdir(mode=0o700)
    (folder/'private').mkdir()
    (folder/'gate').mkdir()
    entry=fog.portal()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE decisions(lane TEXT PRIMARY KEY,seed INTEGER,arm TEXT,
                      model TEXT,input TEXT,args TEXT,result TEXT, UNIQUE(seed,arm))''')
        for k,n,a,m,v in inputs(parents,data):
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,NULL,NULL)',(k,n,a,m,json.dumps(v)))
            (folder/'gate'/k).write_bytes(entry)
            print(m,k)


def read(folder,parents,data):
    selections={}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'rename database')
        rows=list(db.execute('SELECT * FROM decisions ORDER BY rowid'))
        require(len(rows)==24,'rename seats')
        for row,expected in zip(rows,inputs(parents,data),strict=True):
            k,n,a,m,v,args,out=row
            require((k,n,a,m,json.loads(v))==expected and args and out,k)
            act=submit(expected[-1],json.loads(args))
            require(act==json.loads(out),k)
            seq=ids(n,data)
            selections[n,a]=[seq[j-1] for j in act]
    return selections


def retire(folder,parents,data):
    read(folder,parents,data)
    entry=fog.portal()
    files={p.name for p in (folder/'gate').iterdir()}
    require(files=={v[0] for v in inputs(parents,data)},'rename roster')
    require(all((folder/'gate'/k).read_bytes()==entry for k in files),'rename gates')
    (folder/'gate').rename(folder/'private/closed')


def score(selection,truth):
    ans=marks(selection)
    pairs=sum(truth[j]==truth[k] for j in SITES for k in range(j) if ans[j]==ans[k])
    return fit(ans,truth,SITES),pairs


def report(folder,parents,data):
    sel=read(folder,parents,data)
    truth=check_event(parents,data).truth['y']
    stats=defaultdict(Counter)
    for n in SEEDS:
        u,y=(score(sel[n,a],truth) for a in 'uy')
        m=MODELS[n%4]
        print('renumber',n,m,'wrong first',u,'right first',y)
        for label in ('all','cross' if m!=MODELS[0] else 'within',m):
            s=stats[label]
            s['n']+=1
            for a,(f,b) in zip('uy',(u,y)):
                s[a+' complete']+=int(f==16)
                s[a+' fit']+=f
                s[a+' right pairs']+=b
            s['u higher' if u>y else 'tie' if u==y else 'y higher']+=1
    for name,c in stats.items():
        print('rename totals',name,dict(c))
    return stats


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    parent=audit(root)
    results=tide.read(root/'tide',parent)
    fog.read(root/'fog',parent,results)
    {'init':prepare,'report':report,'retire':retire}[sys.argv[2]](root/'rename',parent,results)
