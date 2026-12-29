"""One pass, two demonstrated matches, tested in every labeling."""
from collections import Counter
from plate import ABC,ORDERS,compact,settings,table,teach,wear,rows,cols

LABELS = [(r,c,tuple(3*int(i)+int(j) for i in r for j in c)) for r in ORDERS for c in ORDERS]


def inspect(law,spec):
    p,H,i,j = spec
    x,loss,shed = teach(p,H,i,j,law)
    swapped,l2,s2 = teach(p,H,i,j,law,cols='10')
    assert (loss,shed)==(l2,s2)
    seen = set()
    for r,c,indices in LABELS:
        z,y,a = teach(p,H,i,j,law,r,c)
        assert (y,a)==(loss,shed) and tuple(z[k] for k in indices)==x
        target = ''.join(c[r.index(k)] for k in ABC)
        seen.add((target,r[2],r[:2]))
    assert len(seen)==36
    byrow,bycol,other,standing = [],[],[],[]
    for w in range(7):
        h = wear(x,w)
        assert loss+shed+sum(x)-sum(h)+sum(h)==12*p
        a,b,c = rows(h),cols(h),rows(wear(swapped,w))
        assert c==a.translate(str.maketrans('01','10'))
        byrow.append(a)
        bycol.append(b)
        other.append(c)
        standing.append(str(sum(h)))
    return (law,*spec,compact(x),loss,shed,*(','.join(z) for z in (standing,byrow,bycol,other)))


def tables():
    data = []
    histogram = Counter()
    for law in ('cap','drop'):
        for spec in settings():
            record = inspect(law,spec)
            data.append(record)
            for wait,(a,b,c) in enumerate(zip(*(v.split(',') for v in record[9:]))):
                histogram[law,wait,a,b,c] += 1
    assert len(data)==18240 and sum(histogram.values())*36==4596480
    return {'initial.tsv':table('law p H i j base wear shed stock rows cols swap',data),
            'counts.tsv':table('law w rows cols swap combinations scenes',
                               [(*k,v,36*v) for k,v in sorted(histogram.items())])}
