from functools import lru_cache
from itertools import combinations,permutations
from hashlib import sha256
from pathlib import Path
import json
import trial

@lru_cache(None)
def forms(g,n,k):
    out={}
    for extra in combinations(set(combinations(range(n),2))-g,k):
        full=g.union(extra)
        todo=[0]
        seen=set()
        while todo:
            v=todo.pop()
            if v not in seen:
                seen.add(v)
                todo.extend(j if i==v else i for i,j in full if v in (i,j))
        if len(seen)!=n:
            continue
        codes={}
        for order in permutations(range(n)):
            code=tuple(sorted(tuple(sorted((order.index(i),order.index(j)))) for i,j in full))
            codes.setdefault(code,[]).append(order)
        best=min(codes)
        out.setdefault(best,[]).extend(codes[best])
    return out

def audit(a,b,n,k):
    left,right=forms(a,n,k),forms(b,n,k)
    options={tuple(q[p.index(i)] for i in range(n))
             for key in left.keys()&right.keys() for p in left[key] for q in right[key]}
    assert options==set(trial.worlds(a,b,n,k))
    def answer(x,y):
        images={frozenset((p[x[0]],p[x[1]])) for p in options}
        state=('conflict' if not images else 'no' if frozenset(y) not in images
               else 'yes' if len(images)==1 else 'open')
        return state,tuple(len(set(p[i] for p in options)) for i in x)
    return answer

def controls():
    path=frozenset([(0,1),(1,2),(2,3)])
    fake=path-{(0,1)}|{(0,3)}
    star=frozenset([(0,1),(0,2),(0,3)])
    middle=(1,2)
    for g,y,expected in [(path,middle,'yes'),(path,(0,1),'no'),
                         (fake,(2,3),'yes'),(star,(0,1),'conflict')]:
        assert audit(path,g,4,0)(middle,y)[0]==expected
    assert audit(path,path,4,0)((0,1),(0,1))[0]=='open'
    assert {trial.edge((0,1),p)==(0,1) for p in [(0,1,2,3),(3,2,1,0)]}=={True,False}
    # Same records, exceptional target rule puts the pad on a terminal edge.
    assert audit(path,path,4,0)(middle,middle)[0]=='yes' and middle!=(0,1)
    split=frozenset([(0,1),(0,2),(1,2),(3,4)])
    assert audit(split,split,5,1)((3,4),(3,4))==('yes',(2,2))

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    for line in Path('checks.txt').read_text().splitlines():
        digest,name=line.split()
        assert sha256(Path(name).read_bytes()).hexdigest()==digest
    controls()
    for k in (0,1):
        for n in (4,5):
            r=trial.run(n,k,audit)
            assert r==json.loads(Path('r%d%d.json'%(k,n)).read_text())
            assert r['graphs']=={4:6,5:21}[n]
            assert not (r['wrong'] or r['conflict'] or r['swap'])
            if n==5:
                assert min(r['yes'],r['no'],r['open'],r['both'])>0
                if k:
                    assert r['yes_open']*10>=9*(r['yes_open']+r['yes_yes'])
                    assert sum(r[s] for s in ['yes_open','yes_yes','no_open','no_no','open_open'])==r['queries']
            print(n,k,r['queries'],'OK')
