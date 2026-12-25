"""Finite, on-device handoff for two steps after the switch."""
import fcntl
import os
from pathlib import Path
import secrets
import sys
import time
from loam import station as io
from loam.surface import require
from loam.world import fingerprint
from . import world

HERE=Path(__file__).resolve().parent


def sources():
    from commons import panel
    paths={f:HERE/f for f in ('PLAN.md','world.py','station.py','book.py','__init__.py')}
    for name,files in [('loam',('surface','station','check','world','book','traces','roster')),
                       ('canopy',('world','book'))]:
        for f in files:
            paths[f'{name}-{f}.py']=HERE.parent/name/(f+'.py')
    paths['vector.py']=Path(panel.__file__)
    paths['source.md']=HERE.parent/'loam/live/22/F0.md'
    return paths


def parents():
    world.origins.cache_clear()
    prior=world.origins()
    return {k:list(v) for k,v in sorted(prior.items())}


def prepare(root,gate,lab):
    os.umask(0o077)
    require(not any(root.iterdir()) and not any(gate.iterdir()) and not lab.exists(),'fresh folders only')
    require(root.stat().st_dev==gate.stat().st_dev,'shared volume required')
    first=parents()
    require(len(first)==world.BLOCKS*2,'incomplete assignment')
    for folder in ('frozen','ground','sealed','archive','audit'):
        (root/folder).mkdir(mode=0o700)
    for f,path in sources().items():
        io.write(root/'frozen'/f,path.read_bytes())
    # The original observation sheets are checked privately. Only openings enter the growth kernel.
    io.write(root/'frozen'/'openings.json',first)
    values=secrets.SystemRandom().sample(range(1000,10000),world.TOTAL)
    plan=dict(rows=list(world.schedule()),gate=str(gate),lab=str(lab))
    for case,value in zip(plan['rows'],values,strict=True):
        case['name']='v'+str(value)+str(sum(map(int,str(value)))%10)
    io.write(root/'frozen'/'plan.json',plan)
    io.write(root/'LOCK.json',{p.name:fingerprint(p.read_bytes()) for p in sorted((root/'frozen').iterdir())})
    lab.mkdir(mode=0o700)
    io.write(lab/'roster.py',(root/'frozen'/'loam-roster.py').read_bytes())
    return plan


def verify(root):
    files=sources()
    hashes=io.read(root/'LOCK.json')
    require(set(hashes)==set(files)|{'plan.json','openings.json'},'changed source set')
    for f,h in hashes.items():
        data=(root/'frozen'/f).read_bytes()
        require(fingerprint(data)==h,'archived code changed')
        if f in files:
            require(data==files[f].read_bytes(),'different live source')
    plan=io.read(root/'frozen'/'plan.json')
    require(io.read(root/'frozen'/'openings.json')==parents(),'paired inputs changed')
    require(Path(plan['lab'],'roster.py').read_bytes()==files['loam-roster.py'].read_bytes(),'wrong roster')
    for c,original in zip(plan['rows'],world.schedule(),strict=True):
        require(c==dict(original,name=c['name']),'altered allocation')
    require(len({c['name'] for c in plan['rows']})==world.TOTAL,'reused participant name')
    return plan


def run(root,plan,limit=None):
    gate,lab=Path(plan['gate']),Path(plan['lab'])
    code=(root/'frozen'/'loam-surface.py').read_bytes()
    initial=io.read(root/'frozen'/'openings.json')
    rows=plan['rows']
    children={c['parent']:c for c in rows if c['parent']}
    for c in rows:
        if c['gen']==1:
            prior=world.incoming(c,{},initial)
            io.write(root/'ground'/c['id'],world.check_field(c,prior))
    left=[c for c in rows if not (root/'sealed'/c['id']).exists()]
    last=None
    start=time.monotonic()
    while True:
        pending=[]
        if left:
            wave=[c for c in left if (c['seed']//8,c['gen'])==(left[0]['seed']//8,left[0]['gen'])]
            for c in wave:
                v=io.read(root/'ground'/c['id'])
                prior=(io.read(root/'sealed'/c['parent'])['row']['answer']['picks']
                       if c['parent'] else world.incoming(c,{},initial))
                require(v==world.check_field(c,prior),'ground changed before access')
                row,n=io.close(root,gate,c,v,code)
                if row is None:
                    pending.append([c['name'],c['model'],n])
                    continue
                if c['id'] in children:
                    next_case=children[c['id']]
                    crop=world.check_field(next_case,row['answer']['picks'])
                    io.write(root/'ground'/next_case['id'],crop)
                db=io.database(root/'archive',c['name'])
                io.write(root/'sealed'/c['id'],dict(seq=len(rows)-len(left)+1,
                         row=row,digest=fingerprint(db.read_bytes())))
                left.remove(c)
                print('sealed',len(rows)-len(left),c['id'],flush=True)
            if not pending and left:
                continue
        state=dict(sealed=len(rows)-len(left),pending=pending,total=len(rows))
        if state!=last:
            io.write(lab/'queue.json',state,once=False)
            last=state
        if not left or limit is not None and time.monotonic()-start>=limit:
            return state
        time.sleep(.4)


if __name__=='__main__':
    os.umask(0o077)
    mode,*args=sys.argv[1:]
    if mode=='prepare':
        root,gate,lab=map(lambda n:Path(n).resolve(),args)
        prepare(root,gate,lab)
        print('lock',fingerprint((root/'LOCK.json').read_bytes()))
    elif mode=='run':
        root=Path(args[0]).resolve()
        with (root/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            print(run(root,verify(root)))
    else:
        raise SystemExit('prepare ROOT GATE LAB | run ROOT')
