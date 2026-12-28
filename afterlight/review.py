"""Companion review for a failed path to the same entry. The original audit stays frozen."""
from collections import Counter
from pathlib import Path
import sys

from renewal.kin.audit import host
from loam import station as base
from loam.reconcile import reconcile_one
from loam.surface import require, dump
from . import station, pages, verify


from copy import deepcopy
import re


def same_gate_failure(k,receipt,gate):
    # The failed OS-level invocation could not run the entry module.
    require(k=='02-09-S' and len(receipt['turns'])==1,'no technical ruling for this seat')
    name=receipt['name']
    path=gate+'/'+name
    malformed=path+'/'+name
    calls=receipt['turns'][0]['commands']
    require(len(calls)==5,'not the reviewed sequence')
    bad,retry=calls[1:3]
    shell='/bin/zsh -lc "python3 -B '+malformed+" bend 'wvaas'"+'"'
    suffix=": can't open file '"+malformed+"': [Errno 20] Not a directory\n"
    require(bad['lab'] and not bad['clipped'] and bad['status']=='failed' and bad['exit']==2 and
            bad['command']==shell and
            re.fullmatch(r'/[A-Za-z0-9_./@-]+/Python'+re.escape(suffix),bad['output']) and
            retry['command']==shell.replace(malformed,path) and retry['exit']==0 and
            retry['status']=='completed' and retry['id']!=bad['id'],'different failed command or retry')
    # Only in this in-memory copy mark the proven failure for loam's explicit accounting.
    copy=deepcopy(receipt)
    copy['turns'][0]['commands'][1]['command']='[omitted]'
    return copy,bad['id']


def review(k,record,value,gate):
    counts,issues=reconcile_one(record,value,gate)
    if k=='02-09-S':
        require(issues==['failure'] and counts['actions']==counts['matched'],'unexpected strict result')
        marked,identifier=same_gate_failure(k,value,gate)
        counts,issues=reconcile_one(record,marked,gate,identifier)
        require(counts['failed_target']==1 and counts['actions']==counts['matched'],'lost error')
        counts['duplicated_gate_name']+=1
    return counts,issues


def one(root, primary='one', second=None, complete=False):
    plan = station.verify(root)
    h, roster, status = station.snapshot(root, plan)
    g=plan['gen']
    require(station.incoming(root,g)==pages.incoming(g),'wrong transfer')
    published = pages.replay(g,strict=complete)
    require(all(k in h and h[k]==r for k,r in published.items()), 'unmatched pages')
    verify.audit(g,published, strict=complete)
    confirmed, stats = {}, {}
    if complete:
        require(status['complete'] and published==h, 'pending publication')
        r = base.read(root/'audit'/(primary+'.json'))
        if second:
            require(r == base.read(root/'audit'/(second+'.json')), 'different host read')
        confirmed, stats = host(r, roster, plan)
        for label in (primary, second):
            if label:
                require({p.stem for p in (root/'visits'/label).glob('*.json')}==set(confirmed),
                        'extra or missing identities')
    totals, models = Counter(), Counter()
    ids = set()
    errors, exceptions = [], []
    for c,name in roster:
        k = c['id']
        file = root/'visits'/primary/(name+'.json')
        if k not in h or not file.exists():
            require(not complete, 'missing receipt')
            continue
        value = base.read(file)
        if second:
            require(value==base.read(root/'visits'/second/file.name), 'different visitor read '+k)
        require(value['name']==name and value['id'] not in ids and value['turns']
                and (not complete or confirmed[name]==value['id']), 'identity mismatch')
        ids.add(value['id'])
        result, row = station.checked(root, c, name, base.read(root/'sealed'/k), details=True)
        require(result == h[k], 'replay mismatch')
        counts, issues = review(k,dict(row,model=c['model']), value, plan['gate'])
        if issues:
            errors.append((k,issues))
        totals.update(counts)
        totals.update(visits=1, turns=len(value['turns']), numeric=len(row['attempts']),
                      trials=len(result['tests']), passes=int(result['info']['end'] is None))
        models[c['model']] += 1
    if errors:
        raise ValueError('unreconciled '+str(errors))
    require(totals['matched'] == totals['actions'], 'operation gap')
    return dict(complete=complete, double_read=bool(second), host=stats,
                model_counts=dict(models), activity=dict(totals), scope_exceptions=exceptions,
                visits_without_extra_tools=len(ids)-len(exceptions))


def release(root,stage):
    from .station import verify,snapshot,s,w
    plan=verify(root)
    block=plan['gen']
    h,roster,status=snapshot(root,plan)
    require(stage in w.waves(block)[:-1] and status['sealed']==sum(len(w.order(g)) for g in w.waves(block) if g<=stage)
            and not status['complete'] and not status['pending'],'not a generation boundary')
    require(h==pages.replay(block,False) and
            one(root)['activity']['visits']==len(h), 'missing public record or visitor read')
    s.write(root/'clear'/str(stage),{w.key(stage,b,t):w.consequence(h[w.key(stage,b,t)])
                                     for b,t in w.order(stage)})
    print('released after',stage,'checked',len(h))


if __name__ == '__main__':
    final = '--complete' in sys.argv[2:]
    print(dump(one(Path(sys.argv[1]),second='two' if final else None,complete=final)))
