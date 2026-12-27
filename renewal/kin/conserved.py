"""A legitimate pair of harvests with all fruit identities and cell totals conserved."""
from collections import Counter
import sys

from ..breath import check as prior
from . import twin, world as w
from .surface import require,dump

PAIR={6:'y!=7 and(x+(4*y+2)%12)%10<21-(y+1)%4-3*((y+5)%11) or y//2==2',
      7:'y<13 and(x+(4*y+2)%12)%10>=21-(y+1)%4-3*((y+5)%11)'}


def check(pair=PAIR):
    d=twin.prove(pair)
    a,b=d['edits']
    require(not any(q['lost'] or q['gained'] for q in (a,b)),'different harvest observables')
    visited=[]
    for term in ('actual','replacement'):
        visits=tuple(frozenset(prior.picks(z[term],14)) for z in (a,b))
        visited.append(visits)
    before,after=visited
    change=[sorted(x-y) for x,y in zip(before,after)]
    require(a['changed']==b['changed'] and
            all(sum(i in m for m in before)==sum(i in m for m in after) for i in range(140)),
            'column exposure differs')
    require(all(before[k]-after[k]==after[1-k]-before[1-k] for k in (0,1)),'not an exchange')
    d['from_first'],d['from_second']=change
    d['visits_per_cell']=[sum(i in m for m in before) for i in range(140)]
    return d


if __name__=='__main__':
    both=check()
    path=w.HERE/'conserved.json'
    if '--write' in sys.argv:
        path.write_text(dump(both)+'\n')
    else:
        require(path.read_text()==dump(both)+'\n','witness drift')
    print(len(both['from_first']),len(both['from_second']),dict(Counter(both['visits_per_cell'])))
