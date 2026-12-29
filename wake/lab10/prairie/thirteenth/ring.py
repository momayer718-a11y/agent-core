"""Experiment 3. Simultaneous lifting at all stations of a cycle."""
from collections import Counter
from itertools import product
from hoist import save, tab
from network import FIELDS, TRACE, actual, circle, operate

SAMPLE = (8,1,1,5,1,1)
KEY = ['m','b','C','W','H','F2']


def grid():
    yield from product(range(4,11),(1,2),(1,2),range(1,11),range(1,7),range(6))


def build():
    rows = {a:[KEY+FIELDS] for a in ('moving','parallel','empty')}
    trace = [TRACE]
    counts = Counter()
    for case in grid():
        m,b,c,w,h,f2 = case
        for arm in rows:
            data = operate(circle(m),b,c,w,h,f2,arm,trace if case==SAMPLE else None)
            if data is None:
                rows[arm].append((*case,*(['']*len(FIELDS))))
                counts[arm,int(f2>0),'cut','cut','cut'] += 1
                continue
            rows[arm].append((*case,*data))
            top,final,bearing = [actual(tuple(map(int,x))) for x in data[3:6]]
            def kind(k):
                return {0:'none',2:'two',m:'all'}.get(k,'middle')
            counts[arm,int(f2>0),kind(top),kind(final),kind(bearing)] += 1
    out = {'ring_'+name+'.csv':tab(data) for name,data in rows.items()}
    out['ring_trace.csv'] = tab(trace)
    out['ring.csv'] = tab([['arm','friction','top','final','bearing','count'],
                           *[(*k,v) for k,v in sorted(counts.items())]])
    return out


if __name__ == '__main__':
    save(build())
