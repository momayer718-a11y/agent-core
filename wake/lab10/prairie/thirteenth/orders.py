"""Experiment 4. All orders at all four sites."""
from collections import Counter
from itertools import product, permutations
from hoist import save, tab
from network import FIELDS, operate, word


def rails():
    choices = []
    for first in (1,2,3,0):
        rest = [r for r in range(4) if r != first]
        choices.append([(first,*p) for p in permutations(rest)])
    yield from product(*choices)


def kind(final, steps):
    if not steps:
        return 'idle'
    if final == '0123':
        return 'all'
    if any(str(i)==v for i,v in enumerate(final)):
        return 'partial'
    return 'miss'


def build():
    orders = list(rails())
    totals, changes = Counter(), Counter()
    out = {}
    for f in (0,1,2):
        records = [['W','H','path0','path1','path2','path3',*FIELDS]]
        for w in range(1,7):
            previous = {}
            for h in range(1,4):
                for scheme in orders:
                    data = operate(scheme,1,1,w,h,f)
                    if data is None:
                        result = 'cut'
                        balanced = None
                        data = ['']*len(FIELDS)
                    else:
                        result = kind(data[4],data[6])
                        balanced = int(len(set(data[4]))==4)
                    exposed = int(scheme[0][1] == 0 and scheme[3][1] == 1)
                    totals[f,w,h,exposed,result,balanced] += 1
                    records.append((w,h,*map(word,scheme),*data))
                    if h>1:
                        changes[f,w,h,previous[scheme],result] += 1
                    previous[scheme] = result
        out['order'+str(f)+'.csv'] = tab(records)
    out['orders.csv'] = tab([['F2','W','H','predicted_trap','result','permutation','count'],
                              *[(*k,v) for k,v in sorted(totals.items())]])
    out['longer.csv'] = tab([['F2','W','new_H','before','after','count'],
                              *[(*k,v) for k,v in sorted(changes.items())]])
    return out


if __name__ == '__main__':
    save(build())
