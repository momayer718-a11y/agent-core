"""Fresh 16-island holdout for a fixed, tie-aware provenance decoder."""
from contextlib import closing
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys

from . import fog,tide
from .host import MODELS, SITES, lane, open_db, require, rng, submit

ISLES=range(16)
ARMS='XYM'
PASSES='psf'  # producer, sand reader, masked reader


@dataclass
class Terrain:
    source: str
    want: int
    labels: dict
    surface: list
    sand: set
    echo: list


def land(i):
    block=i//4
    r=rng('drift',i,'ground')
    x,y=r.choice([-1,1]),r.choice([-1,1])
    s=[['浅' if p%8<4 else '深','横' if p%4<2 else '竖'] for p in SITES]
    labels={'X':[x if a=='浅' else -x for a,b in s],
            'Y':[y if b=='横' else -y for a,b in s]}
    mixture=[]
    for p in range(0,8,2):
        first,second=r.sample('XY',2)
        mixture.extend([labels[first][p],labels[second][p+1]])
    labels['M']=mixture
    return Terrain('XY'[block%2],1-2*(block//2),labels,s,
                   set(rng('drift',i,'sand').sample(SITES,8)),
                   rng('drift',i,'echo').sample(range(10,100),16))


def ids(i,g):
    return rng('drift',i,'p' if g=='p' else 'r','addresses').sample(SITES,16)


def model(i,g):
    return MODELS[(i+(0 if g=='p' else 1+(i//4)%3))%4]


def view(i,g,a,prior):
    c=land(i)
    names=ids(i,g)
    if g=='p':
        def symbol(p):
            if p>=8:
                return '·'
            return '阳' if c.labels[a][p]>0 else '阴'
        return dict(surface=[c.surface[p]+[symbol(p)] for p in names],want='阳' if c.want>0 else '阴')
    holes=set(prior[i,'p',a])
    require(len(holes)==8 and g in 'sf','reader')
    tab=[['白' if p in c.sand else '黑','·' if p in holes else c.echo[p]] for p in names]
    return dict(table=tab if g=='s' else [row[1:] for row in tab])


def entries():
    return {'p':Path(__file__).with_name('door.py').read_bytes(),
            's':tide.portal(),'f':fog.portal()}


def seats(stage):
    require(stage in (0,1),'drift stage')
    cases=[(i,g,a) for i in ISLES for g in ('p' if stage==0 else 'sf') for a in ARMS]
    rng('drift','shuffle',stage).shuffle(cases)
    for i,g,a in cases:
        yield lane(i,10+PASSES.index(g),a),i,g,a,model(i,g)


def prepare(folder,stage):
    if stage==0:
        folder.mkdir(mode=0o700)
        (folder/'private').mkdir()
        (folder/'gate').mkdir()
        data={}
    else:
        require(stage==1 and (folder/'private/closed-0').is_dir(),'close the producers')
        data=read(folder,0)
    portals=entries()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS decisions(
           lane TEXT PRIMARY KEY, island INTEGER, phase TEXT, arm TEXT,
           model TEXT,input TEXT,args TEXT,result TEXT,UNIQUE(island,phase,arm))''')
        for k,i,g,a,m in seats(stage):
            v=view(i,g,a,data)
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,?,NULL,NULL)',(k,i,g,a,m,json.dumps(v)))
            (folder/'gate'/k).write_bytes(portals[g])
            print(m,k)


def read(folder,through=1):
    data={}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'holdout integrity')
        rows=list(db.execute('SELECT * FROM decisions ORDER BY rowid'))
        cases=[case for stage in range(through+1) for case in seats(stage)]
        require(len(rows)==len(cases)==(48 if through==0 else 144),'holdout seats')
        for row,expected in zip(rows,cases,strict=True):
            k,i,g,a,m,v,args,out=row
            spec=view(i,g,a,data)
            require((k,i,g,a,m)==expected and json.loads(v)==spec and args and out,(k,'holdout'))
            act=submit(spec,json.loads(args))
            require(act==json.loads(out),k)
            names=ids(i,g)
            data[i,g,a]=[names[j-1] for j in act]
    return data


def retire(folder,stage):
    read(folder,stage)
    gates=folder/'gate'
    requirements={k:g for k,i,g,a,m in seats(stage)}
    portals=entries()
    require(set(requirements)=={p.name for p in gates.iterdir()},'open seats')
    require(all((gates/k).read_bytes()==portals[g] for k,g in requirements.items()),'portal')
    gates.rename(folder/'private'/f'closed-{stage}')
    if stage==0:
        gates.mkdir()


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    {'init':prepare,'retire':retire}[sys.argv[2]](root/'drift',int(sys.argv[3]))
