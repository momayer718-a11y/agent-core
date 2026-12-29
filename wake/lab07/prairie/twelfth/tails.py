"""Read the already specified accepted traces, including initially unasked rows."""
from plate import ABC, Key, compact, decode, read, rows, cols, table
from use import HEAD, readout


def tables():
    days,tail = [],[]
    for item in read('orders'):
        if item['status']!='ok':
            continue
        k = Key(*(int(item[q]) for q in HEAD.split()))
        arm,order = item['arm'],item['order']
        spec = *k,arm,order
        h = k.ready()
        a = b = eq = 0
        start = int(item['start'])
        for n in range(int(item['steps'])):
            v,r = rows(h),order[n%3]
            days.append((*spec,n,int(n>=start),compact(h),sum(h),r,v,cols(h)))
            if n>=start:
                a += v==ABC
                b += cols(h)==ABC
                eq += h[:3]==h[3:6]==h[6:9]
            answer,h = readout(k,h,r,arm)
            assert answer==r
        assert h==decode(item['end'])
        tail.append((*spec,start,item['period'],a,b,eq))
    assert len(tail)==808
    return {'tail.tsv':table(HEAD+' arm order start period allRows allCols equalRows',tail),
            'steps.tsv':table(HEAD+' arm order n cycle h mass query rows cols',days)}
