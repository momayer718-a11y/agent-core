"""The same permutation can move labels or lamps. No new model choices."""
from collections import Counter
from itertools import product
from pathlib import Path
import json
import sys

from . import consume, port, world


def assess(h,d):
    pairs=Counter()
    cohorts=Counter()
    for i in world.ISLES:
        original=world.order(i,'A')
        rotated=world.order(i,'B')
        lamps=world.table(h,i)
        moved={p:lamps[s] for p,s in zip(rotated,original,strict=True)}
        for j in world.PLATES:
            truth=world.goals(h,i)[j]
            group={world.manual_fee(i,g,j):d[g,i,j] for g in 'AD'}
            combined=(group[0]['picked']==group[4]['picked']
                      and {group[0]['method'],group[4]['method']}=={'take','wire'})
            if combined:
                pairs['pairs']+=1
            for fee,a in group.items():
                form=a['method']
                hits={}
                for names,signals in product((False,True),repeat=2):
                    mapping=rotated if names else original
                    surface=moved if signals else lamps
                    visible=[surface[q] for q in mapping]
                    output=port.machine(a['tool'],visible) or []
                    positions={mapping[x-1] for x in output}
                    condition=('moving_names' if names else 'fixed_names')+(
                               '_moving_lamps' if signals else '_fixed_lamps')
                    k=len(positions&truth)
                    hits[names,signals]=k
                    for key in (str(fee),form):
                        cohorts[condition+' '+key]+=k
                        if combined:
                            pairs[condition+' '+key]+=k
                    if not names and not signals:
                        port.valid(positions==world.contacts(i,'A',a),'initial form')
                if form=='wire':
                    port.valid(all(hits[0,b]==hits[1,b] for b in (0,1)),'wire depends on numbering')
                if form=='take':
                    port.valid(all(hits[a,0]==hits[a,1] for a in (0,1)),'pins depend on lamps')
    port.valid(pairs['moving_names_fixed_lamps wire']==pairs['fixed_names_moving_lamps take'] and
               pairs['moving_names_fixed_lamps take']==pairs['fixed_names_moving_lamps wire'],
               'mirror failed')
    for category in ('0','4'):
        opposite='4' if category=='0' else '0'
        port.valid(pairs['moving_names_fixed_lamps '+category]==pairs['fixed_names_moving_lamps '+opposite],
                   'fee reversal')
    return dict(all=cohorts,matched=pairs)


def report(base):
    return assess(*consume.first_group(base))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
