"""Optional slow check: actually iterate 18 x 10! assignments, no subset recurrence."""
from itertools import permutations
from collections import Counter
from . import renaming, world as w
from .surface import require


def count_literal(b):
    lay=w.layout(b)
    names=lay['names'][2]
    def look(side):
        edges=w.trace(w.target(b,side),lay['rotors'][1])
        occupied={u for e in edges for u in e}
        left=next(i for i in w.target(b,side) if i not in occupied)
        right=next(i for i in range(10) if i not in occupied and i!=left)
        (i,j),(k,l)=((u,v) for u,v in edges if u in w.target(b,side))
        (m,n),(p,q)=((u,v) for u,v in edges if u not in w.target(b,side))
        # Literally read the four pairs in lexical order of the earlier endpoint.
        # Require the earlier singleton to agree with the first two pairs.
        def exact(perm):
            first=min(perm[i],perm[j])
            second=min(perm[k],perm[l])
            third=min(perm[m],perm[n])
            fourth=min(perm[p],perm[q])
            if perm[left]<perm[right]:
                return max(first,second)<min(third,fourth)
            return max(third,fourth)<min(first,second)
        return exact
    x,y=look('A'),look('B')
    observed=Counter(x(perm)+y(perm) for perm in permutations(names))
    require([observed[i] for i in range(3)]==renaming.pair(b)['counts'],'renaming disagreement')
    return sum(observed.values())


if __name__=='__main__':
    print('verified',sum(count_literal(b) for b in w.SEEDS),'shared renamings')
