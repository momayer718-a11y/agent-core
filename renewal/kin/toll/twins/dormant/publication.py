"""Optional verification at the station. Only the aggregate integers leave the station."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
import sys

from loam import station as base
from . import history, pages, station, world as w
from .surface import dump, require


def check(root,hashes):
    plan=station.verify(root)
    h,roster,status=station.snapshot(root,plan)
    gen=plan['gen']
    commits=hashes[gen]
    links=pages.incoming(gen)
    require(station.incoming(root,gen)==links and pages.replay(gen)==h,
            'sealed visit or transfer mismatch')
    gate,lab=map(Path,(plan['gate'],plan['lab']))
    require(status==base.read(lab/'queue.json') and status['complete'] and not status['pending'],
            'still pending')
    n=len(h)
    require(n==len(commits)==len(roster),'visit count')
    require({p.name for p in gate.iterdir()}==set(plan['names'][:n])
            and all(p.read_bytes()==base.CLOSED for p in gate.iterdir()),'unexpected public object')
    require(set((root/'archive').iterdir())=={base.database(root/'archive',name) for _,name in roster}
            and {p.name for p in (root/'sealed').iterdir()}==set(h)
            and {p.name for p in (root/'ground').iterdir()}==set(h),'extra files')
    expected={str(g) for g in w.waves(gen)[:-1]}
    require({p.name for p in (root/'clear').iterdir()}==expected,'bad release count')
    require(all(w.decode(c['seed'],c['gen'],c['view']['input'])==links[c['id']]
                for c,_ in roster if c['gen']==w.waves(gen)[0]),'invalid initial contacts')
    for g in w.waves(gen)[1:]:
        before=[root/'sealed'/c['id'] for c,_ in roster if c['gen']==g-1]
        after=[root/'ground'/c['id'] for c,_ in roster if c['gen']==g]
        ready=(root/'clear'/str(g-1)).stat().st_mtime_ns
        require(max(p.stat().st_mtime_ns for p in before)<=ready<=min(p.stat().st_mtime_ns for p in after),
                'adjacent stages overlap')
    order=sorted(h,key=lambda k:h[k]['info']['seq'])
    seals=[(root/'sealed'/k).stat().st_mtime for k in order]
    opened=committed=confirmed=finished=attempts=0
    batches=[]
    delays=[]
    for raw in (root/'stream.log').read_text().splitlines():
        when,kind,*other=raw.split()
        utc=datetime.fromisoformat(when).timestamp()
        i=int(other[0])
        if kind=='committed':
            require(i==committed+1 and other[1:]==[order[i-1],commits[i-1]],'commit record')
            committed=i
        elif kind=='confirmed':
            require(i==committed>confirmed and other[1:]==[commits[i-1]],'confirmation')
            batches.append(i-confirmed)
            delays.extend(utc-int(x) for x in seals[confirmed:i])
            confirmed=i
        elif kind=='retry':
            require(i==committed and i>confirmed,'stale retry')
            attempts+=1
        elif kind=='opened':
            require(i==committed,'wrong initial cut')
            opened+=1
        elif kind=='finished':
            require(finished==0 and n==confirmed==i,'wrong final cut')
            finished=i
        else:
            raise ValueError('unexpected event')
    require(opened>0 and committed==confirmed==finished==len(delays)==n and min(delays)>=0,'unpublished')
    return dict(block=gen,visits=n,closed_gates=n,contact_lists=len(links or {}),
                verified_boundaries=len(expected),extra_transfers=0,archived_databases=n,untaken=0,
                starts=opened,remote_checks=len(batches),batch_sizes=dict(Counter(batches)),
                push_retries=attempts,seconds_median=median(delays),seconds_max=max(delays))


if __name__=='__main__':
    current=max(g for g in w.STAGES if any(p.name!='README.md' for p in pages.live(g).glob('*.md')))
    print(dump(check(Path(sys.argv[1]),history.verify(current,strict=False))))
