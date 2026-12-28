"""Local double-read checks. No application identities or wall times are printed."""
from pathlib import Path
import sys
from loam.station import read
from . import station, world as w
from .surface import dump, require


def visit_times(times,records,seen,turns,commands):
    starts=[]
    ends=[]
    require(set(times)==set(records),'different visitor coverage')
    for name,item in records.items():
        v=times[name]
        require(v['name']==item['name']==name and item['id']==v['id'] and v['id'] not in seen,'duplicate visit')
        seen.add(v['id'])
        last=0
        for clock,receipt in zip(v['turns'],item['turns'],strict=True):
            require(receipt['status']=='completed' and clock['id']==receipt['id'] and
                    clock['id'] not in turns,'turn overlap')
            turns.add(clock['id'])
            a,b,d=clock['at'],clock['end'],clock['duration']
            require(a>=last and b>=a and d>=0 and abs(d-1000*(b-a))<=1000,'timestamp mismatch')
            last=b
            starts.append(a)
            ends.append(b)
            for op in receipt['commands']:
                require(op['id'] and op['id'] not in commands,'duplicate command')
                commands.add(op['id'])
    require(len(ends)>=len(records)>0,'empty timing')
    return min(starts),max(ends)


def check(roots):
    seen,turns,commands=set(),set(),set()
    prev=None
    boundaries=0
    total=0
    for g,root in enumerate(roots,1):
        plan=station.verify(root)
        require(plan['gen']==g,'wrong generation')
        times=read(root/'audit'/'onetimes.json')
        require(times==read(root/'audit'/'twotimes.json') and len(times)==w.SIZE[g],'timing readback')
        def receipts(which):
            return {p.stem:read(p) for p in sorted((root/'visits'/which).glob('*.json'))}
        records=receipts('one')
        require(records==receipts('two') and set(records)==set(plan['names']),'wrong record set')
        visit_times(times,records,seen,turns,commands)
        old=set()
        for a in range(1,g):
            old.update(station.verify(roots[a-1])['names'])
        require(set(plan['reserved'])==old and old.isdisjoint(plan['names']),'gate overlap')
        for gen in w.waves(g):
            keys=[w.key(gen,b,t) for b,t in w.order(gen)]
            names=[read(root/'sealed'/k)['name'] for k in keys]
            first=min(times[k]['turns'][0]['at'] for k in names)
            last=max(times[k]['turns'][-1]['end'] for k in names)
            if prev is not None:
                require(prev<first,'overlapping cohorts')
                boundaries+=1
            prev=last
        total+=w.SIZE[g]
    require(total==len(seen)>0,'visit count')
    return dict(verified_readbacks=2,distinct_visitors=total,distinct_turns=len(turns),
                distinct_commands=len(commands),strictly_separated_boundaries=boundaries)


if __name__=='__main__':
    print(dump(check(list(map(Path,sys.argv[1:])))))
