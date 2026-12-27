"""Report any elapsed-clock disagreements without reclassifying them as strict passes.

Time of day and service duration are observations, not rewards or visitor gates.
No time fields are corrected, and no per-seat assessment is dropped.
"""
from datetime import datetime
from pathlib import Path
import sys
from loam.station import read
from . import station, world as w, chronology
from .surface import dump,require


def elapsed(a,b,d):
    require(a<=b and d>=0,'invalid timing')
    gap=1000*(b-a)-d
    return gap if abs(gap)>1000 else None


def retry_pairs(path):
    events=[line.split() for line in path.read_text().splitlines()]
    return [(int(k),int(datetime.fromisoformat(t).timestamp()))
            for t,kind,k,*_ in events if kind=='retry']


def check(roots):
    seen=set()
    labels=set()
    turns=set()
    commands=set()
    prior_end=None
    flagged=[]
    completed=0
    boundaries=0
    for a,root in enumerate(roots,1):
        plan=station.verify(root)
        require(plan['gen']==a and labels==set(plan['reserved']),'wrong cohort')
        times=read(root/'audit'/'onetimes.json')
        require(times==read(root/'audit'/'twotimes.json') and len(times)==w.SIZE[a],'time readbacks')
        def get(folder):
            return {p.stem:read(p) for p in (root/'visits'/folder).glob('*.json')}
        records=get('one')
        require(records==get('two') and set(records)==set(plan['names'])==set(times),'different identities')
        retries=retry_pairs(root/'stream.log')
        for g in w.waves(a):
            start=[]
            end=[]
            for b,t in w.order(g):
                k=w.key(g,b,t)
                doc=read(root/'sealed'/k)
                name=doc['name']
                rec=records[name]
                raw=times[name]
                require(name==rec['name']==raw['name'] and name not in labels and
                        raw['id']==rec['id'] and rec['id'] not in seen,'duplicate visitor')
                labels.add(name)
                seen.add(rec['id'])
                last=0
                for clock,turn in zip(raw['turns'],rec['turns'],strict=True):
                    require(turn['id']==clock['id'] and turn['id'] not in turns and
                            turn['status']=='completed','incomplete or duplicate turn')
                    turns.add(turn['id'])
                    x,y,d=clock['at'],clock['end'],clock['duration']
                    require(x>=last,'local chronology')
                    last=y
                    gap=elapsed(x,y,d)
                    if gap is not None:
                        flagged.append(dict(visit=k,block=a,seq=doc['seq'],wall_seconds=y-x,
                                     duration_ms=d,difference_ms=gap,
                                     overlapping_push_retries=[n for n,at in retries if x<=at<=y]))
                    start.append(x)
                    end.append(y)
                    for op in turn['commands']:
                        require(op['id'] and op['id'] not in commands,'repeated command')
                        commands.add(op['id'])
            require(len(start)==len(end)>=len(w.order(g)),'missing time rows')
            if prior_end is not None:
                require(prior_end<min(start),'overlapping adjacent generations')
                boundaries+=1
            prior_end=max(end)
            completed+=len(w.order(g))
    require(len(seen)==completed==len(labels)>0,'scope mismatch')
    try:
        original=chronology.check(roots)
    except ValueError as e:
        require(str(e)=='timestamp mismatch' and flagged,'other clock failure')
        original=None
    require((not flagged)==(original is not None),'unexpected strict outcome')
    result=dict(verified_readbacks=2,distinct_visitors=completed,distinct_turns=len(turns),
                distinct_commands=len(commands),strictly_separated_boundaries=boundaries)
    if original is not None:
        require(result==original,'disagreement with strict auditor')
    return dict(**result,strict_duration_check=original is not None,
                duration_agree=len(turns)-len(flagged),duration_exceptions=flagged)


if __name__=='__main__':
    print(dump(check(list(map(Path,sys.argv[1:])))))
