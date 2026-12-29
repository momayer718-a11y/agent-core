"""First experiment. Preserve every normalized seed and full eventual circuit."""
from collections import Counter, defaultdict
from rings import (Press, rules, starts, family, readout, spin, table, read,
                   roll, transform, endtype, batches)

FIELDS='g start kind firstEnd period circuit final stopped blank ill'
LABELS=('S','T','+','-','zero','stop','other','cut')


def trace(machine,h):
    path,at,v=machine.path(h)
    kinds=[readout(x) for x in path]
    blank=sum(y=='B' for y in kinds)
    ill=sum(y=='X' for y in kinds)
    if at is None:
        return len(path),'-',v,'cut',blank+ill,blank,ill
    assert v==path[at]
    cycle=path[at:]
    return at,len(cycle),','.join(cycle),endtype(cycle),blank+ill,blank,ill


def tables():
    schemes,weights,summary=[],[],[]
    indexed = [(h,readout(h),family(h)) for h in starts()]
    assert len(indexed)==5040
    refs = Counter(key for h,kind,key in indexed)
    origin = {}
    results = {}
    batch=[]
    part=1
    for g,(code,ratios) in enumerate(rules().items(),1):
        press=Press(code)
        schemes.append((g,len(ratios),code))
        weights.extend((a,b,g) for a,b in ratios)
        data = defaultdict(Counter)
        for h,k,shape in indexed:
            origin[h]=(k,shape,refs[shape])
            y = trace(press,h)
            batch.append((g,h,k,*y))
            data[k][y[3]]+=1
            assert press.step(h[::-1])==press.step(h)[::-1]
            assert press.step(roll(h,1))==roll(press.step(h),1)
            assert press.step(transform(h,1))==transform(press.step(h),1)
        for k,c in sorted(data.items()):
            summary.append((g,k,sum(c.values()),*(c[key] for key in LABELS)))
        if g%6==0:
            results[f'traces{part}.tsv']=table(FIELDS,batch)
            batch=[]
            part+=1
    if batch:
        results[f'traces{part}.tsv']=table(FIELDS,batch)
    results['laws.tsv']=table('g n code',schemes)
    results['weights.tsv']=table('a b g',weights)
    results['shapes.tsv']=table('start kind representative normalized',((k,*v) for k,v in origin.items()))
    results['starts.tsv']=table('g kind count strictPlus strictMinus loosePlus looseMinus zero stop other cut',summary)
    return results
