"""A matched read with one column withheld. See FOG.md."""
from contextlib import closing
from collections import Counter,defaultdict
import json
import os
from pathlib import Path
import sys

from .host import ISLANDS, MODELS, SITES, addresses, audit, lane, open_db, require, rng, submit
from .measure import fit, marks, flip_reference, raw
from . import tide, tide_stats


def portal():
    before=tide.portal().decode()
    after=before.replace('编号  沙色  回声','编号  回声')
    require(before!=after,'column')
    return after.encode()


def inputs(parents,data):
    order=[(i,a) for i in ISLANDS for a in 'ytur']
    rng('fog','order').shuffle(order)
    for i,a in order:
        v=tide.view(i,4,a,tide.coast(i,parents),data)
        yield lane(i,5,a),i,a,MODELS[i%4],dict(table=[[x[1]] for x in v['table']])


def prepare(folder,parents,data):
    folder.mkdir(mode=0o700)
    (folder/'private').mkdir()
    (folder/'gate').mkdir()
    entry=portal()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE decisions(lane TEXT PRIMARY KEY,island INTEGER,arm TEXT,
                      model TEXT,input TEXT,args TEXT,result TEXT, UNIQUE(island,arm))''')
        for k,i,a,m,v in inputs(parents,data):
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,NULL,NULL)',(k,i,a,m,json.dumps(v)))
            (folder/'gate'/k).write_bytes(entry)
            print(m,k)


def read(folder,parents,data):
    alternative={k:v for k,v in data.items() if k[1]==3}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'fog database')
        rows=list(db.execute('SELECT * FROM decisions ORDER BY rowid'))
        require(len(rows)==48,'fog rows')
        for row,expected in zip(rows,inputs(parents,data),strict=True):
            k,i,a,m,v,args,out=row
            require((k,i,a,m,json.loads(v))==expected and args and out,(k,'incomplete or bad input'))
            act=submit(expected[-1],json.loads(args))
            require(act==json.loads(out),k)
            ids=addresses(i,4)
            alternative[i,4,a]=[ids[j-1] for j in act]
    return alternative


def retire(folder,parents,data):
    read(folder,parents,data)
    entry=portal()
    files={p.name for p in (folder/'gate').iterdir()}
    require(files=={v[0] for v in inputs(parents,data)},'fog roster')
    require(all((folder/'gate'/k).read_bytes()==entry for k in files),'fog gates')
    (folder/'gate').rename(folder/'private/closed')


def compare(parents,data,alt):
    ds=[]
    totals=defaultdict(Counter)
    for i in ISLANDS:
        c=tide.coast(i,parents)
        diff=0
        for a in 'ytur':
            label=a if a in 'yt' else c.fallback
            truth=c.truth[label]
            prior=marks(data[i,3,a if a!='r' else label])
            right=raw(prior,[x*c.want for x in truth],SITES)//2
            gaps=marks(c.random_holes) if a=='r' else prior
            for name,source in [('sand',data),('fog',alt)]:
                ans=marks(source[i,4,a])
                gapfit=fit(ans,gaps,SITES)
                priorfit=fit(ans,prior,SITES)
                correct=fit(ans,truth,SITES)
                values=Counter(n=1,read=int(gapfit==16),old=int(priorfit==16),
                               matches_sand=int(fit(ans,marks(c.sand),SITES)==16),
                               matches_truth=int(correct==16),fit_truth=correct,fit_old=priorfit)
                diff+=(1 if name=='fog' else -1)*values['read']
                groups=['all','random' if a=='r' else 'real']
                if a!='r':
                    groups.append(('correct',right))
                    if right==0:
                        print('inverse',i,a,name,dict(values))
                for group in groups:
                    totals[name,group].update(values)
        ds.append(diff)
    print('read gaps island change',ds,'tails',flip_reference(ds))
    for key,counts in totals.items():
        print('fog comparison',key,dict(counts))
    return totals,ds


def report(folder,parents,data):
    alt=read(folder,parents,data)
    tide_stats.stage(parents,alt,4)
    compare(parents,data,alt)


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    parents=audit(root)
    results=tide.read(root/'tide',parents)
    {'init':prepare,'report':report,'retire':retire}[sys.argv[2]](root/'fog',parents,results)
