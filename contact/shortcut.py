"""Is the measure of persistence inflated by the contact surface reappearing?"""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from . import consume, world
from .loops import bits
from .port import valid


def report(base):
    h,d=consume.first_group(base)
    totals={}
    sections={}
    for i in world.ISLES:
        seeds={'M':bits(h[i]['M'])}
        goal=bits(h[i]['good'])
        for rename in (True,False):
            layers=consume.cards(h,d,i,rename)
            first=None
            for scramble,rule in product((False,True),('normal','exact','near')):
                key='-'.join(['rename' if rename else 'static',
                              'mixed' if scramble else 'coupled',rule])
                entry=consume.process(layers,goal,seeds,scramble,False,random_reference=False,
                                      follow_rule=rule)['M']
                if first is None:
                    first=entry['at_least_1']
                valid(first==entry['at_least_1'],'changed first step')
                totals.setdefault(key,Counter()).update(entry)
                sections.setdefault(key,[]).append({k:float(v) for k,v in entry.items()})
    return dict(totals={key:{k:float(v) for k,v in results.items()} for key,results in totals.items()},
                islands=sections)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
