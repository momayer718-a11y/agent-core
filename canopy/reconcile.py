"""Read-only reconciliation between the six-world allocation, application and public record."""
from collections import Counter
from pathlib import Path
import sys
from loam import reconcile as observer,station as io,world,check
from loam.surface import require,dump
from . import station,book


def audit(root, label='host-current', final=False, public=None, *, engine=station, ledger=book):
    plan=engine.verify(root)
    ids,complete,host_stats=observer.host(root,plan,label,final)
    data=ledger.replay(strict=final) if public is None else public
    output=Counter()
    models=Counter()
    issues={}
    technical={}
    turns=set()
    timing={}
    second=0
    verified=set()
    for c in plan['rows']:
        k,name=c['id'],c['name']
        if k not in data:
            continue
        r=data[k]
        require(r['view']==io.read(root/'ground'/k),'unexpected condition')
        db=io.database(root/'archive',name)
        seal=io.read(root/'sealed'/k)
        require(seal['digest']==world.fingerprint(db.read_bytes()), 'altered archive')
        row,n=check.inspect(db,name,r['view'],details=True)
        require({x:y for x,y in row.items() if x!='ops'}==seal['row'],'different snapshot')
        require(ledger.public_log(row,seal['seq'])==r['info'],'different log')
        ledger.verify_private(row,r)
        gate=Path(plan['gate'])
        require(not io.database(gate,name).exists() and (gate/name).read_bytes()==io.CLOSED,'gate open')
        src=root/'participants'/(name+'.json')
        if not src.exists() or name not in complete:
            continue
        a=io.read(src)
        require(a['name']==name and a['id']==ids[name] and len(a['turns'])==complete[name],'identity')
        timing[k]=(a['turns'][0]['start'],a['turns'][-1]['end'])
        for turn in a['turns']:
            require(turn['id'] not in turns,'reused turn')
            turns.add(turn['id'])
        copy=root/'reread'/(name+'.json')
        if copy.exists():
            require(io.read(copy)==a,'changed receipt')
            second+=1
        stats,extra=observer.reconcile_one(dict(row,model=c['model']),a,plan['gate'])
        if extra:
            issues[k]=extra
        if stats['errors'] or stats['past_limit'] or stats['closed'] or len(a['turns'])>1:
            technical[k]=dict(stats,turns=len(a['turns']))
        models[a['model']]+=1
        output.update(stats)
        verified.add(k)
    overlaps=[c['id'] for c in plan['rows'] if c.get('parent') in timing and c['id'] in timing
              and timing[c['parent']][1] and timing[c['id']][0]<timing[c['parent']][1]]
    if final:
        require(len(data)==len(verified)==second==len(plan['rows']),'incomplete visit set')
        require(not list(Path(plan['gate']).glob('*.sqlite')),'still available')
    return dict(public=len(data),host=host_stats,checked=len(verified),second=second,
                totals=dict(output),models=dict(models),exceptions=issues,technical=technical,turn_overlap=overlaps)


if __name__=='__main__':
    print(dump(audit(Path(sys.argv[1]),final='--final' in sys.argv)))
