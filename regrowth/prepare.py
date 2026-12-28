"""Create a private, independent database per entrance and freeze all input bytes."""
from pathlib import Path
from contextlib import closing
import json,os,sqlite3,sys
from commons import panel,material
from . import surface,roster
from .environments import TOTAL,schedule,visit,confirm_legacy,check,dump,digest

FILES=['__init__.py','environments.py','surface.py','prepare.py','roster.py','PLAN.md','criteria.py']


def packed():
    # Embed only the old numerical interpreter. No load of experimental history or control code.
    src=Path(panel.__file__).read_text()
    prefix=src[:src.index('def panel_text(')]
    accept=src[src.index('def accepted('):src.index('def step(')]
    entry=Path(surface.__file__).read_text()
    result=(prefix+accept+entry[entry.index('LIMIT=24'):]).encode()
    compile(result,'panel','exec')
    return result


def save(file,content):
    with file.open('xb') as f:
        f.write(content if isinstance(content,bytes) else (dump(content)+'\n').encode())


def entrance(gate,name,view,executable):
    script=gate/name
    save(script,executable)
    dbpath=gate/('.'+name+'.sqlite')
    check(not dbpath.exists(),'occupied')
    with closing(sqlite3.connect(dbpath)) as db,db:
        db.executescript('''
            create table visit(name text primary key,view text,answer text,n integer);
            create table ops(seq integer primary key,args text,kind text,msg text);
        ''')
        db.execute('insert into visit values(?,?,NULL,0)',(name,dump(view)))


def make(root,gate,lab,legacy):
    os.umask(0o077)
    check(not any(gate.iterdir()) and not lab.exists(),'only empty new directories')
    check(root.is_dir() and not (root/'SEALED').exists(),'only new studies')
    facts=confirm_legacy(legacy)
    source=root/'frozen'
    source.mkdir(mode=0o700)
    here=Path(__file__).parent
    for name in FILES:
        save(source/name,(here/name).read_bytes())
    for name,file in [('legacy-math.py',Path(panel.__file__)),('legacy-readings.py',Path(material.__file__))]:
        save(source/name,file.read_bytes())
    script=packed()
    save(source/'entrance',script)
    schedule1=list(schedule())
    check(len(schedule1)==TOTAL==len({t['name'] for t in schedule1}),'bad roster')
    plan=[]
    pool={}
    for row in schedule1:
        i,g=row['seed'],row['arm']
        if (i,g) not in pool:
            pool[i,g]=visit(i,g)
        v,key=pool[i,g]
        name=row['name']
        entrance(gate,name,v,script)
        plan.append(dict(row,view=digest(v),first=digest(surface.show(v)),key=key))
    # No seed, conditions, measurements, model responses or scoring keys in coordinator's list.
    public=dict(gate=str(gate),items=[{k:r[k] for k in ['name','model','phase']} for r in schedule1])
    save(source/'roster.json',public)
    save(source/'plan.json',dict(old=facts,cases=plan))
    hashes=[digest(p.read_bytes())+'  frozen/'+p.name for p in sorted(source.iterdir())]
    save(root/'SEALED',('\n'.join(hashes)+'\n').encode())
    lab.mkdir(mode=0o700)
    for k in ('roster.json','roster.py'):
        save(lab/k,(source/k).read_bytes())
    print('sealed inputs',len(plan),'distinct panels',len(pool),'source count',len(hashes))


if __name__=='__main__':
    make(*(Path(s).resolve() for s in sys.argv[1:]))
