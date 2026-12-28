"""Check private, local Lab activity against withdrawn gates. Print totals only."""
from collections import Counter
from pathlib import Path
import sys

from renewal.kin.audit import host
from loam import station as base
from loam.reconcile import reconcile_one
from loam.surface import require, dump
from . import station, pages, verify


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
        counts, issues = reconcile_one(dict(row,model=c['model']), value, plan['gate'])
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


if __name__ == '__main__':
    final = '--complete' in sys.argv[2:]
    print(dump(one(Path(sys.argv[1]),second='two' if final else None,complete=final)))
