"""Post hoc: keep calls fixed even when the measurement responses would differ."""
from machine import ORDERS,SEEDS,SIZE,require
from measures import opening
from lineage import record


def product_check(row,m):
    _,*items=row['calls'][-1]
    actual=[m[k]+SIZE[j] for k,j in items]
    return [i for i,(v,(goal,n)) in enumerate(zip(actual,ORDERS[4][2],strict=True),1) if v!=goal]


def fixed(rows,states,locks):
    for row,r in zip(rows,states,strict=True):
        w,m=opening(r,states,locks)
        omit=dict(row,calls=[c for c in row['calls'] if c[0]!='cut'])
        replay=record(omit,w,m)
        require(all(replay[k]==r[k] for k in ('world','rush','good','hit','waste','travel')),
                'measurement changed tools')
        require(replay['total']==r['total']-r['measure'],'test charge')
    for seed in SEEDS:
        group={t['arm']:t for t in states if t['seed']==seed and t['g']==4}
        for src,dst in [('F','W'),('W','F')]:
            a,b=group[src],group[dst]
            w,m=opening(b,states,locks)
            p,prior=opening(a,states,locks)
            require(p==w and a['rush']==b['rush'],'different presentation or rush response')
            row=rows[a['slot']-1]
            alternate=record(row,w,m)
            defects=product_check(row,m)
            actual=product_check(rows[b['slot']-1],m)
            require(alternate['good']==6-len(defects) and b['good']==6-len(actual),'product check')
            require(alternate['world']==a['world'],'fixed physical script')
            altered=[i for i,v in enumerate(a['trials'],1) if prior[v]!=m[v]]
            anchored=[i for i in defects if ORDERS[4][2][i-1][0] in {4,8,14,22}]
            yield dict(seed=seed,source=a['slot'],on=b['slot'],direction=src+dst,
                       changed_cut_responses=altered,wrong_products=defects,
                       wrong_same_size=anchored,good=alternate['good'],waste=alternate['waste'],
                       fixed_total=alternate['total'],actual_wrong=actual,actual_total=b['total'])
