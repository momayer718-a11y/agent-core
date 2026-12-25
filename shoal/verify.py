"""Read-only review of a sealed live run; never contacts models."""
from collections import Counter
from pathlib import Path
import sqlite3
import sys

from . import active, blindspots, counterfactual, lineage, measure, menu, nulls, order, paired, relay, selection, story, swap
from .audit import audit, check
from .host import MODELS


def verify(root):
    data = audit(root)
    for path,n,m in [(root,96,156),(root/'order',20,40),(root/'active',32,64)]:
        with sqlite3.connect((path/'private/actions.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            check(db.execute('SELECT count(*),count(answer) FROM plays').fetchone()==(n,n),n)
            check(db.execute('SELECT count(*) FROM moves').fetchone()==(m,),m)
    bodies = active.bodies(root,data)
    check(len(bodies)==16,'actors')
    displays = list(active.readers(root,data))
    for left,right in zip(displays[::2],displays[1::2],strict=True):
        check(left[:2]==right[:2] and left[2]!=right[2] and left[4]==right[4],'pair')
        for key in ['radar','want','quality']:
            check(left[5][key]==right[5][key],'paired sensor')
        for a,b in zip(left[5]['items'],right[5]['items'],strict=True):
            check(a['body']==b['body'],'paired body')
    check(len(list(order.results(root,data)))==20,'rotated choices')
    check(len(list(active.results(root,data)))==32,'paired choices')
    path,roads=lineage.trace(data)
    for (key,j),chain in path.items():
        check(data[key].origins[j]==chain[0],'gene')
        check(len({data[p].answer['body'][j] for p in chain})==1,'mutation')
    for (key,j),chain in roads.items():
        check(data[key].roads[j]==chain[0],'route')
    print('96 main, 20 independent reorder, 16 living maps, 32 paired readers verified')
    print('A counts in display, by treatment')
    for t in (0,1):
        group = [v for i,k,a,lane,o,v in displays if a==t and k==0]
        print(t,Counter(sum(b['body'][p-1]=='A' for p in b['route']) for v in group for b in v['items']))
    print('correct and uptake totals by generation')
    for t in range(6):
        rows = [x for x in data.values() if x.key[1]==t]
        print(t,sum(x.hits for x in rows),sum(x.answer['codes'].count('M') for x in rows),
              sum(len(x.answer['copied']) for x in rows))
    measure.report(data)
    story.report(data)
    for loose in [False,True]:
        print('content only',loose)
        lineage.details(data,loose)
        lineage.tournament(data,loose)
        nulls.rank_null(data,loose)
        selection.selection(data,loose)
    nulls.within(data)
    print(counterfactual.contrasts(data.values()))
    print(blindspots.compare(data.values()))
    for k,model in enumerate(MODELS):
        print(model,blindspots.compare([x for x in data.values() if x.key[2]==k]))
    order.report(root,data)
    active.report(root,data)
    paired.compare(root,data)
    swap.report(root,data)
    menu.report(root,data)
    assigned = Counter(k for i,t,k in data)
    assigned.update(x.key[2] for x,*_ in order.results(root,data))
    assigned.update((k+1)%4 for i,k,*_ in active.parents(data))
    assigned.update(k for i,k,*_ in displays)
    tests = {(i,k,t):(sites,v) for i,k,t,lane,sites,v in swap.pairs(data)}
    assigned.update(k for i,k,t in tests)
    for i,k,t,lane,sites,v,selected in menu.menus(root,data):
        other,base = tests[i,k,t]
        check(other==sites and base['items'][0] in v['items'], 'intervention pairing')
        check(all(v[a]==base[a] for a in ['want','quality','radar']), 'same conditions')
        check(len(set(selected))==4 and '可靠性未知' in menu.preview(v), 'menu choices')
        assigned[k] += 1
    relay.report(root,data)
    assigned.update(k for i,k,*_ in relay.cohort(relay.sources(root,data)))
    check(assigned==Counter({k:65 for k in range(4)}),'model assignment')
    print('verified',assigned.total(),'sealed outcomes, assigned per model',dict(assigned))


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve())
