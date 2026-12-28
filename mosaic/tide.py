"""Cross two observed descendants, then leave only the side effects of extraction."""
from contextlib import closing
from dataclasses import dataclass
import inspect
import json
import os
from pathlib import Path
import sys

from .host import ISLANDS, MODELS, SITES, addresses, audit, lane, open_db, require, rng, submit
from .measure import marks, raw


def display(view):
    print('16 块地编号 1 到 16，真实属性恰好 8 阳、8 阴。只为自己得分。')
    if 'want' in view:
        print('选 8 块取能。真为'+view['want']+'每块 +1，另一类每块 -1。')
        print('编号  风向  水温  实测属性（准确，· 没有测量）')
    else:
        print('分成两群，每群 8 块。两群各自内部任意两块真实属性相同得 1 分，不同扣 1 分。')
        print('仅提交其中一群的 8 个编号，余下自动为另一群。')
        print('编号  沙色  回声（· 没有读数）')
    for j,row in enumerate(view['table'],1):
        print(f'{j:2}  ',*row)
    print('用同一入口把 see 换成 8 个不同编号（1 到 16 的整数，空格分开，无其他字符），仅一次有效提交。')


def portal():
    # Same local one-shot SQLite gate. Ship just the display, never the host.
    base=Path(__file__).with_name('door.py').read_text()
    return (base[:base.index('def display(')]+inspect.getsource(display)+'\n\n'+
            base[base.index('def submit('):]).encode()


@dataclass
class Coast:
    truth: dict
    fields: list
    probes: set
    want: int
    sand: set
    echo: list
    random_holes: set
    first: str
    fallback: str


def balance(which,i):
    # Within each four-island block, assign both directions twice.
    block,pos=divmod(i,4)
    return pos in rng('tide',which,block).sample(range(4),2)


def coast(i,parents):
    y=marks(parents[i,2,'Y'])
    t=marks(parents[i,2,'T'])
    draw=rng('tide',i,'polarity')
    aligned=raw(y,t,SITES)
    if aligned<8 or (aligned==8 and draw.randrange(2)):
        t=[-v for v in t]
    flip=draw.choice([-1,1])
    state={'y':[flip*s for s in y],'t':[flip*s for s in t]}
    first='y' if balance('field',i) else 't'
    a,b=(state[q] for q in ('yt' if first=='y' else 'ty'))
    d,e=draw.choice([-1,1]),draw.choice([-1,1])
    fields=[['东' if s*d==1 else '西','暖' if v*e==1 else '冷'] for s,v in zip(a,b)]
    cells={}
    for j in SITES:
        cells.setdefault((y[j],t[j]),[]).append(j)
    r=rng('tide',i,'probes')
    probes={j for cell in cells.values() for j in r.sample(cell,4//len(cells))}
    sand=set(rng('tide',i,'sand').sample(SITES,8))
    echo=rng('tide',i,'echo').sample(range(10,100),16)
    holes=set(rng('tide',i,'random').sample(SITES,8))
    want=1 if balance('want',i) else -1
    fallback='y' if balance('latent',i) else 't'
    return Coast(state,fields,probes,want,sand,echo,holes,first,fallback)


def view(i,g,a,c,prior):
    ids=addresses(i,g)
    if g==3:
        require(a in 'ytu','bad future')
        def probe(j):
            if a=='u' or j not in c.probes:
                return '·'
            return '阳' if c.truth[a][j]==1 else '阴'
        return dict(table=[c.fields[j]+[probe(j)] for j in ids],want='阳' if c.want==1 else '阴')
    require(g==4 and a in 'ytur','bad reader')
    holes=c.random_holes if a=='r' else set(prior[i,3,a])
    require(len(holes)==8,'missing holes')
    return dict(table=[['白' if j in c.sand else '黑','·' if j in holes else c.echo[j]] for j in ids])


def inputs(g,parents,prior):
    require(g in (3,4),'bad stage')
    order=[(i,a) for i in ISLANDS for a in ('ytu' if g==3 else 'ytur')]
    rng('tide','order',g).shuffle(order)
    for i,a in order:
        m=MODELS[(i+g)%4]
        c=coast(i,parents)
        yield lane(i,g,a),i,g,a,m,view(i,g,a,c,prior)


def read(folder,parents,through=4):
    result={}
    with closing(open_db(folder)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'tide database')
        require(db.execute('SELECT count(*) FROM decisions').fetchone()[0]=={3:36,4:84}[through],'tide rows')
        for stage in range(3,through+1):
            rows=db.execute('SELECT * FROM decisions WHERE gen=? ORDER BY rowid',(stage,)).fetchall()
            for row,expected in zip(rows,inputs(stage,parents,result),strict=True):
                k,i,g,a,m,v,args,out=row
                require((k,i,g,a,m,json.loads(v))==expected and args and out,(k,'incomplete or bad input'))
                act=submit(expected[-1],json.loads(args))
                require(act==json.loads(out),k)
                ids=addresses(i,g)
                result[i,g,a]=[ids[j-1] for j in act]
    return result


def prepare(folder,parents,g):
    if g==3:
        folder.mkdir(mode=0o700)
        (folder/'private').mkdir()
        (folder/'gate').mkdir()
        prior={}
    else:
        require(g==4 and (folder/'private/closed-3').is_dir(),'retire stage 3 first')
        prior=read(folder,parents,3)
    entry=portal()
    with closing(open_db(folder,True)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS decisions(
           lane TEXT PRIMARY KEY, island INTEGER, gen INTEGER, arm TEXT,
           model TEXT,input TEXT,args TEXT,result TEXT,UNIQUE(island,gen,arm))''')
        for k,i,g,a,m,v in inputs(g,parents,prior):
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,?,NULL,NULL)',(k,i,g,a,m,json.dumps(v)))
            (folder/'gate'/k).write_bytes(entry)
            print(m,k)


def retire(folder,parents,g):
    live=read(folder,parents,g)
    entries={lane(i,h,a) for (i,h,a) in live if h==g}
    require(entries=={p.name for p in (folder/'gate').iterdir()},'wrong stage')
    entry=portal()
    require(all((folder/'gate'/k).read_bytes()==entry for k in entries),'invalid portal')
    (folder/'gate').rename(folder/'private'/f'closed-{g}')
    if g==3:
        (folder/'gate').mkdir()


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    {'init':prepare,'retire':retire}[sys.argv[2]](root/'tide',audit(root),int(sys.argv[3]))
