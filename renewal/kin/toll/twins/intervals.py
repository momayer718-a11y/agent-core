"""Keep failures of the original duration check. Separately audit interval boundaries.

No clock, command, or original verifier is rewritten. Original duration consistency
is run separately for each visitor. This supplement also checks the on-disk
seal against the visit interval and cross-stage uniqueness of all identities.
"""
from pathlib import Path
import sys

from loam.station import read
from . import chronology, station, world as w
from .surface import require, dump


def person(when,item,case,seq,g,seal,seen,turns,commands):
    name=item['name']
    require(name==when['name'] and item['id']==when['id'] and item['id'] not in seen,
            'duplicate visit or mismatched receipt')
    seen.add(item['id'])
    require(len(when['turns'])==len(item['turns'])==1,'multiple turns')
    clock=when['turns'][0]
    receipt=item['turns'][0]
    require(clock['id']==receipt['id'] and receipt['id'] not in turns and
            receipt['status']=='completed','turn status')
    turns.add(receipt['id'])
    for op in receipt['commands']:
        require(op['id'] and op['id'] not in commands,'command mismatch')
        commands.add(op['id'])
    start,stop,duration=clock['at'],clock['end'],clock['duration']
    require(0<start<=seal<=stop and duration>=0,'seal outside visit')
    try:
        chronology.visit_times({name:when},{name:item},set(),set(),set())
    except ValueError as err:
        if str(err)!='timestamp mismatch':
            raise
        return dict(stage=g,sequence=seq,case=case,elapsed_seconds=stop-start,
                    reported_ms=duration,difference_ms=(stop-start)*1000-duration,
                    seal_before_end_seconds=stop-seal)
    return None


def check(roots):
    require(len(roots)==2,'both stages required')
    seen,turns,commands=set(),set(),set()
    anomalies=[]
    stop=None
    for g,root in enumerate(roots,1):
        plan=station.verify(root)
        require(plan['gen']==g,'wrong stage')
        h,roster,status=station.snapshot(root,plan)
        require(status['complete'] and len(h)==len(roster)==w.SIZE[g],'unfinished')
        times=read(root/'audit'/'onetimes.json')
        require(times==read(root/'audit'/'twotimes.json'),'different clock reads')
        def records(which):
            return {p.stem:read(p) for p in (root/'visits'/which).glob('*.json')}
        rows=records('one')
        require(rows==records('two') and set(rows)==set(times)==set(plan['names']),'different receipts')
        starts,ends=[],[]
        for entry,name in roster:
            k=entry['id']
            seq=h[k]['info']['seq']
            require(rows[name]['name']==name and entry['model']==rows[name]['model'],'wrong name or model')
            seal=int((root/'sealed'/k).stat().st_mtime)
            err=person(times[name],rows[name],k,seq,g,seal,seen,turns,commands)
            if err:
                anomalies.append(err)
            starts.append(times[name]['turns'][0]['at'])
            ends.append(times[name]['turns'][0]['end'])
        if stop is not None:
            require(stop<min(starts),'overlapping shifts')
        stop=max(ends)
    require(len(seen)==len(turns)==sum(w.SIZE.values()),'coverage')
    try:
        chronology.check(roots)
        strict=True
    except ValueError as err:
        if str(err)!='timestamp mismatch':
            raise
        strict=False
    require(strict==(not anomalies),'strict duration result')
    return dict(verified_readbacks=2,strictly_separated_boundaries=1,
                distinct_visitors=len(seen),distinct_turns=len(turns),distinct_commands=len(commands),
                seals_in_interval=len(seen),strict_duration_check=strict,
                consistent_durations=len(seen)-len(anomalies),duration_exceptions=anomalies)


if __name__=='__main__':
    print(dump(check([Path(s) for s in sys.argv[1:]])))
