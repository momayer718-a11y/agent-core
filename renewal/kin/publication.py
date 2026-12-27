"""Optional verification at the station. Only the aggregate integers leave the station."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
import sys

from loam import station as base
from . import history, station as kin
from .pulse import station as later
from .surface import dump, require


def check(root,commits,pulse=False):
    station=later if pulse else kin
    plan=station.verify(root)
    h,roster,status=station.snapshot(root,plan)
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
    require({p.name for p in (root/'transfer').iterdir()}==
            (set() if pulse else {'anonymous.json'}),'transfer count')
    order=sorted(h,key=lambda k:h[k]['info']['seq'])
    seals=[(root/'sealed'/k).stat().st_mtime for k in order]
    opened=committed=confirmed=finished=attempts=0
    batches=[]
    delays=[]
    for raw in (root/'audit'/'stream.log').read_text().splitlines():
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
            attempts+=1
        elif kind=='opened':
            opened+=1
        elif kind=='finished':
            finished=i
        else:
            raise ValueError('unexpected event')
    require(committed==confirmed==finished==len(delays)==n and min(delays)>=0,'unpublished')
    return dict(visits=n,closed_gates=n,transfers=0 if pulse else 1,archived_databases=n,untaken=0,
                starts=opened,remote_checks=len(batches),batch_sizes=dict(Counter(batches)),
                push_retries=attempts,seconds_median=median(delays),seconds_max=max(delays))


if __name__=='__main__':
    pulse='--pulse' in sys.argv
    print(dump(check(Path(sys.argv[1]),history.verify(pulse),pulse)))
