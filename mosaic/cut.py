"""Two-edge rerouting, paired with a parity-preserving operation."""
from contextlib import closing
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import sys

from .host import (ISLANDS, MODELS, SITES, addresses, audit, cycle, lane, open_db,
                   render, require, rng, submit, world)
from .measure import fit, flip_reference, marks, roads


def edges(seq):
    return {tuple(sorted(e)) for e in cycle(seq)}


def variants(i,seq):
    draw=rng('arc',i)
    v=seq.copy()
    if draw.randrange(2):
        v.reverse()
    start=draw.randrange(16)
    v=v[start:]+v[:start]
    out={0:seq}
    for l in (7,8):
        alt=v[:l][::-1]+v[l:]
        require(len(edges(seq)&edges(alt))==14,'two-edge operation')
        require(fit(marks(seq[::2]),marks(alt[::2]),SITES)==(16 if l==7 else 8),'parity operation')
        out[l]=alt
    return out


def source(i):
    return 'XY'[i%2]


def inputs(lives):
    order=[(i,l) for i in ISLANDS for l in (7,8)]
    rng('twins').shuffle(order)
    for i,l in order:
        a=source(i)
        route=variants(i,lives[i,1,a])[l]
        yield (lane(i,l,a),i,l,a,MODELS[(i+2)%4],render(i,2,a,route))


def prepare(folder,lives):
    folder.mkdir(mode=0o700)
    (folder/'private').mkdir()
    (folder/'gate').mkdir()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE decisions(lane TEXT PRIMARY KEY,island INTEGER,arc INTEGER,arm TEXT,
                      model TEXT,input TEXT,args TEXT,result TEXT, UNIQUE(island,arc))''')
        for k,i,l,a,m,v in inputs(lives):
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,?,NULL,NULL)',(k,i,l,a,m,json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('door.py'),folder/'gate'/k)
            print(m,k)


def read(folder,lives):
    data={}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'cut database')
        rows=list(db.execute('SELECT * FROM decisions ORDER BY rowid'))
        require(len(rows)==24,'cut roster')
        for row,expected in zip(rows,inputs(lives),strict=True):
            k,i,l,a,m,view,args,result=row
            require((k,i,l,a,m,json.loads(view))==expected and args and result,k)
            act=submit(expected[-1],json.loads(args))
            require(act==json.loads(result),k)
            data[i,l]=[addresses(i,2)[j-1] for j in act]
    return data


def retire(folder,lives):
    read(folder,lives)
    (folder/'gate').rename(folder/'private/closed')


def report(folder,lives):
    data=read(folder,lives)
    by_arm={l:Counter() for l in (0,7,8)}
    effects=[]
    for i in ISLANDS:
        a=source(i)
        old=lives[i,1,a]
        ash=marks(lives[i,0,a])
        seqs=variants(i,old)
        match={}
        original=marks(lives[i,2,a])
        for l in (0,7,8):
            ans=original if not l else marks(data[i,l])
            match[l]=[fit(ans,marks(seqs[j][::2]),SITES) for j in (0,8)]
            c=by_arm[l]
            c['matches own parity']+=fit(ans,marks(seqs[l][::2]),SITES)
            c['exact parity']+=roads(seqs[l],ans,False)==16
            c['contiguous']+=roads(seqs[l],ans,False)==2
            c['agrees natural output']+=fit(ans,original,SITES)
            c['ash']+=fit(ans,ash,SITES)
            c['axis']+=fit(ans,world(i).signs[a],SITES)
            c['truth']+=fit(ans,world(i).signs['T'],SITES)
            if roads(old,ash,False)==16:
                c['initial alternating']+=1
                c['ash with initial alternating']+=fit(ans,ash,SITES)
        d=(match[7][0]-match[7][1]+match[8][1]-match[8][0])/2
        print('two edges',i,a,match,'delta',d)
        effects.append(d)
    print('paired parity effect',sum(effects)/12,flip_reference(effects))
    for l,c in by_arm.items():
        print('arc',l,dict(c))


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    cmd=sys.argv[2]
    {'init':prepare,'report':report,'retire':retire}[cmd](root/'cut',audit(root,2 if cmd=='init' else 3))
