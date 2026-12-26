"""Secondary row comparison recorded before wave five. No new subjects or scheduling."""
from itertools import combinations
import json
from . import pages, verify, metrics as m
from .surface import require

ROWSET = tuple(combinations(range(10),5))
REFERENCE = (0,1,3,6,7)


def signed(points,g):
    small = points&m.SMALL
    return (-1)**g*(2*len(small&m.BASE)-len(small))


def rank(points,g):
    counts = [sum(i//10==row for p in points for i in p&m.SMALL) for row in range(10)]
    total = sum(counts)
    scores = {rows:(-1)**g*(2*sum(counts[i] for i in rows)-total) for rows in ROWSET}
    v = scores[REFERENCE]
    require(v==sum(signed(p,g) for p in points) and len(scores)==252,'row aggregation')
    best = max(scores.values())
    return dict(n=len(points),scores_by_row=counts,net=v,rank=1+sum(s>v for s in scores.values()),
                tied=sum(s==v for s in scores.values()),best=best, gap=best-v,
                winners=[list(t) for t in ROWSET if scores[t]==best])


def compare(rows,g,read):
    """Block balanced, two sides. Show distinct people as a sensitivity check."""
    values = [[read(r) for r in pair] for pair in rows]
    scores = [[signed(y,g) for y in pair] for pair in values]
    unique = {r['case']['id']:read(r) for pair in rows for r in pair}
    pooled = rank([y for pair in values for y in pair],g)
    per_side = [rank(list(col),g) for col in zip(*values,strict=True)]
    leave_one_out = [rank([y for j,pair in enumerate(values) if i!=j for y in pair],g)
                     for i in range(len(values))]
    require(pooled['net']==sum(v['net'] for v in per_side),'paired weighting')
    return dict(by_block=scores, pooled=pooled, unique=rank(list(unique.values()),g),
                per_side=per_side, b_greater=sum(b>a for a,b in scores),
                b_equal=sum(b==a for a,b in scores), positive=sum(y>0 for z in scores for y in z),
                zero=sum(y==0 for z in scores for y in z),
                leave_one_block_out=[[x['rank'],x['tied']] for x in leave_one_out])


def group(r,g,tags=('A','B')):
    rows = [[r[b,g,t] for t in tags] for b in range(1,9)]
    return {label:compare(rows,g,fn) for label,fn in (('fruit',m.fruit),('action',m.mask))}


def report(h):
    r = verify.audit(h)
    return {**{str(g):group(r,g) for g in range(1,5)},
            **{name:group(r,5,tags) for name,tags in m.PAIRS.items()}}


if __name__ == '__main__':
    print(json.dumps(report(pages.replay()),ensure_ascii=False,indent=2,sort_keys=True))
