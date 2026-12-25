"""Finite local study of paired single-fruit interventions."""
import fcntl
import os
from pathlib import Path
import secrets
import sys
import time
from loam import station, book
from loam.surface import require
from loam.world import fingerprint
from . import world

HERE=Path(__file__).resolve().parent
OTHER=HERE.parent/'loam'


def sources():
    paths={f:HERE/f for f in ('PLAN.md','station.py','world.py','book.py','report.py')}
    for f in ('surface.py','check.py','book.py','world.py','station.py','traces.py'):
        paths['loam-'+f]=OTHER/f
    paths['roster.py']=OTHER/'roster.py'
    for key in world.ROOTS:
        paths[key+'.md']=book.path(key)
    from commons import panel
    paths['vector.py']=Path(panel.__file__)
    return paths


def prepare(root, gate, lab):
    os.umask(0o077)
    require(not any(root.iterdir()) and not any(gate.iterdir()) and not lab.exists(),'new site only')
    require(root.stat().st_dev==gate.stat().st_dev,'single volume only')
    for folder in ('frozen','ground','sealed','archive','audit'):
        (root/folder).mkdir(mode=0o700)
    for f,path in sources().items():
        station.write(root/'frozen'/f,path.read_bytes())
    plan=dict(rows=list(world.schedule()),gate=str(gate),lab=str(lab))
    values=secrets.SystemRandom().sample(range(1000,10000),world.TOTAL)
    for case,value in zip(plan['rows'],values,strict=True):
        case['name']='v'+str(value)+str(sum(map(int,str(value)))%10)
        v=world.check_field(case)
        ground=root/'ground'/case['id']
        station.write(ground,v)
        case['hash']=fingerprint(ground.read_bytes())
    station.write(root/'frozen'/'plan.json',plan)
    hashes={p.name:fingerprint(p.read_bytes()) for p in sorted((root/'frozen').iterdir())}
    station.write(root/'LOCK.json',hashes)
    lab.mkdir(mode=0o700)
    station.write(lab/'roster.py',(root/'frozen'/'roster.py').read_bytes())
    return plan


def verify(root):
    files=sources()
    hashes=station.read(root/'LOCK.json')
    require(set(hashes)==set(files)|{'plan.json'},'different sources')
    for f,h in hashes.items():
        require(fingerprint((root/'frozen'/f).read_bytes())==h,'frozen source drift')
        if f in files:
            require(files[f].read_bytes()==(root/'frozen'/f).read_bytes(),'active source drift')
    plan=station.read(root/'frozen'/'plan.json')
    require(Path(plan['lab'],'roster.py').read_bytes()==files['roster.py'].read_bytes(),'wrong roster')
    for c,wanted in zip(plan['rows'],world.schedule(),strict=True):
        v=root/'ground'/c['id']
        require(c==dict(wanted,name=c['name'],hash=fingerprint(v.read_bytes())),'different case')
        require(station.read(v)==world.check_field(c),'different surface')
    require(len({c['name'] for c in plan['rows']})==world.TOTAL,'reused identity')
    return plan


def run(root,plan,limit=None):
    gate,lab=Path(plan['gate']),Path(plan['lab'])
    code=(root/'frozen'/'loam-surface.py').read_bytes()
    rows=plan['rows']
    remaining=[c for c in rows if not (root/'sealed'/c['id']).exists()]
    previous=None
    start=time.monotonic()
    while True:
        pending=[]
        group=remaining[0]['seed']//8 if remaining else None
        for c in remaining[:12]:
            if c['seed']//8!=group:
                break
            v=world.check_field(c)
            row,n=station.close(root,gate,c,v,code)
            if row is None:
                pending.append([c['name'],c['model'],n])
                continue
            db=station.database(root/'archive',c['name'])
            station.write(root/'sealed'/c['id'],dict(seq=len(rows)-len(remaining)+1,
                         row=row,digest=fingerprint(db.read_bytes())))
            remaining.remove(c)
            print('sealed',len(rows)-len(remaining),c['id'],flush=True)
        if not pending and remaining:
            continue
        state=dict(sealed=len(rows)-len(remaining),pending=pending,total=len(rows))
        if state!=previous:
            station.write(lab/'queue.json',state,once=False)
            previous=state
        if not remaining or limit is not None and time.monotonic()-start>=limit:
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
