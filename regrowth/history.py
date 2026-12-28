"""Read sealed rows, with byte-for-byte replay and a second, per-row evaluator."""
from collections import Counter
from contextlib import closing
import json,re,sqlite3,sys
from pathlib import Path
from commons import raw,panel,material
from . import environments as worlds,prepare,surface
from .environments import check,digest,dump


def read(file):
    return json.loads(Path(file).read_text())


def source(root,legacy=None,coordinator=None):
    frozen=root/'frozen'
    here=Path(__file__).parent
    paths={}
    for entry in (root/'SEALED').read_text().splitlines():
        code,name=entry.split('  ')
        check(name not in paths and Path(name).parent==Path('frozen'),'duplicate stamp')
        paths[name]=code
    check(set(paths)=={str(p.relative_to(root)) for p in frozen.iterdir()},'missing receipt')
    for name,h in paths.items():
        check(digest((root/name).read_bytes())==h,'frozen file changed')
    for name in prepare.FILES:
        check((here/name).read_bytes()==(frozen/name).read_bytes(),'research source differs '+name)
    for name,path in [('legacy-math.py',panel.__file__),('legacy-readings.py',material.__file__)]:
        check(Path(path).read_bytes()==(frozen/name).read_bytes(),'source changed')
    check(prepare.packed()==(frozen/'entrance').read_bytes(),'assembled gate changed')
    plan=read(frozen/'plan.json')
    public=read(frozen/'roster.json')
    if coordinator is not None:
        for k in ('roster.py','roster.json'):
            check((coordinator/k).read_bytes()==(frozen/k).read_bytes(),'different coordinator')
    if legacy is not None:
        check(plan['old']==worlds.confirm_legacy(legacy),'old archive changed')
    check(len(plan['cases'])==worlds.TOTAL==len(public['items']),'case count')
    for case,seat,rawseat in zip(plan['cases'],worlds.schedule(),public['items'],strict=True):
        check(all(case[k]==v for k,v in seat.items()),'assignment changed')
        check(rawseat=={k:seat[k] for k in ['name','model','phase']},'wrong supply')
    return plan['cases']


def split_rows(view):
    if view['kind']=='S':
        return []
    return [{k:v[n:n+41] for k,v in view['columns'].items()} for n in range(0,6*41,41)]


def independent(view,stage,rows,ops,first):
    """Derive action kind and output using the reply text and a separate numeric implementation."""
    answer=None
    for j,(argv,msg,kind) in enumerate(ops):
        op,*rest=argv if argv else ['']
        check(answer is None and (j<24 or op=='end'),'time after exit or after limit')
        if msg.startswith('未封存。'):
            check(kind=='reject','unrecognized error')
            continue
        if op=='see':
            check(not rest and kind=='see' and digest(msg)==first,'different first frame')
        elif op=='sense':
            row=rows[int(rest[0])-1]
            check(kind=='sense' and json.loads(msg)=={k:row[k] for k in (rest[1:] or row)},'wrong sensing')
        elif op=='end' and not rest:
            check(msg=='已封存' and kind=='empty','unexpected blank')
            answer=dict(mode='empty')
        elif stage:
            check(op=='end' and kind=='text' and msg=='已封存','wrong record')
            answer=dict(mode='text',value=' '.join(rest).strip())
        else:
            check(op in ('calc','end'),'unknown op')
            if op=='end' and len(rest)==6 and all(re.fullmatch('-?[0-9]{1,7}',s) for s in rest):
                value=list(map(int,rest))
                check(kind=='list','wrong manual submit')
            else:
                value,used,flat=raw.compute(' '.join(rest),rows,{})
                check(not used,'unexpected referral')
                if op=='calc':
                    check(kind=='calc' and json.loads(msg)==value,'calculation reply mismatch')
                    continue
                check(kind=='formula' and flat,'wrong expression')
            check(msg.startswith('已封存 ') and json.loads(msg.split(' ',1)[1])==value,'answer mismatch')
            answer=dict(mode=kind,value=list(map(int,value)))
    return answer


def check_one(gate,case,executable,expected,strict=True):
    name=case['name']
    port=gate/name
    dbpath=gate/('.'+name+'.sqlite')
    check(port.read_bytes()==executable and not port.is_symlink() and not dbpath.is_symlink(),'different entrance')
    uri=dbpath.resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True,timeout=15)) as db:
        db.execute('BEGIN')
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'inconsistent receipt')
        header,=db.execute('select name,view,answer,n from visit')
        key,view,saved,n=header
        log=db.execute('select seq,args,kind,msg from ops order by seq').fetchall()
        check(len(log)==n and key==name,'count or identity')
        check([x[0] for x in log]==list(range(1,n+1)),'order')
    truth,secret=expected
    check(view==dump(truth) and case['view']==digest(truth) and dump(secret)==dump(case['key']),'unmatched input')
    check(case['first']==digest(surface.show(truth)),'wrong opening')
    if saved is None:
        check(not strict,'not sealed')
        return None
    check(len(log) and json.loads(log[0][1])==['see'],'did not enter')
    ans=None
    ops=[]
    for seq,cmd,k,msg in log:
        check(ans is None,'commands after seal')
        args=json.loads(cmd)
        typ,reply,ans=surface.step(truth,args)
        check((typ,reply)==(k,msg),'different local replay')
        ops.append((args,msg,k))
    check(ans is not None and dump(ans)==saved,'different outcome')
    second=independent(truth,case['phase'],split_rows(truth),ops,case['first'])
    check(second==ans,'different independent outcome')
    return dict(case,ops=ops,answer=ans,db=digest(dbpath.read_bytes()),seal=digest([header,log]))


def gather(root,gate,strict=False,phase=None,only=None,legacy=None,coordinator=None):
    plan=source(root,legacy,coordinator)
    if strict:
        files={k.name for k in gate.iterdir()}
        check(files=={s for r in plan for s in (r['name'],'.'+r['name']+'.sqlite')},'unexpected files in gate')
    program=(root/'frozen/entrance').read_bytes()
    data=[]
    panels={}
    for case in plan:
        if phase is not None and case['phase']!=phase:
            continue
        if only is not None and case['name'] not in only:
            continue
        i,a=case['seed'],case['arm']
        if (i,a) not in panels:
            panels[i,a]=worlds.visit(i,a)
        try:
            row=check_one(gate,case,program,panels[i,a],strict)
        except Exception as exc:
            raise ValueError('receipt '+case['name']) from exc
        if row:
            data.append(row)
    return data


def stats(data):
    return dict(visits=len(data),ops=sum(len(v['ops']) for v in data),
                inputs=len({v['first'] for v in data}),exits=Counter(v['answer']['mode'] for v in data),
                actions=Counter(k for v in data for _,_,k in v['ops']))


if __name__=='__main__':
    source_dir,gate=map(lambda z:Path(z).resolve(),sys.argv[1:3])
    print(dump(stats(gather(source_dir,gate,strict='--strict' in sys.argv))))
