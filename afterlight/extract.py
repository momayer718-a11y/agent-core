"""Observer-side export of an unlabeled response relation, without an old action."""
import itertools
import json
from collections import Counter
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]/'renewal/kin/toll/twins/dormant'
ARTIFACT=Path(__file__).with_name('spectrum.json')


def measure():
    # Structural inputs only. No work/visit/ledger files or winning answers are read.
    raw=json.loads((SOURCE/'origins.json').read_text())['2']
    fixed=raw['red']+raw['blue']
    loose=sorted(set('0123456789')-set(''.join(raw['blue'])))
    cols=list(map(''.join,itertools.combinations(loose,2)))
    grid=[]
    for tail in itertools.combinations('123456789',4):
        p={'0',*tail}
        def lit(e):
            return int((e[0] in p)==(e[1] in p))
        grid.append((sum(map(lit,fixed)),tuple(map(lit,cols))))
    if len(grid)!=126 or len(cols)!=6:
        raise ValueError('wrong dimensions')
    return grid,cols


def export():
    rows,cols=measure()
    peaks=[bits for b,bits in rows if b==7]
    signatures=[sum(t) for t in zip(*peaks,strict=True)]
    if len(peaks)!=2 or sorted(signatures)!=[0,1,1,1,1,2]:
        raise ValueError('ambiguous reference')
    # Canonicalize even the four interchangeable columns. Drop symbols and identities.
    orders=([signatures.index(0),signatures.index(2),*q]
            for q in itertools.permutations(i for i,n in enumerate(signatures) if n==1))
    def perm(ix):
        counts=Counter((b,''.join(str(bits[i]) for i in ix)) for b,bits in rows)
        return [[b,word,n] for (b,word),n in sorted(counts.items())]
    best=min(perm(ix) for ix in orders)
    if sum(row[2] for row in best)!=126 or len(best)!=22:
        raise ValueError('loss in compression')
    return best


def verify():
    obj=export()
    if json.loads(ARTIFACT.read_text())!=obj:
        raise ValueError('mismatched response spectrum')
    return len(obj)


if __name__=='__main__':
    print(json.dumps(export(),separators=(',',':')))
