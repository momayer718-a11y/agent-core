"""Descriptive ancestry assignment by footprint only. Do not expose this to the actors."""
from collections import Counter
import math
from . import book, world, check


def compare(a,b,u,v,reverse=False):
    correct=check.correlation(a,u)+check.correlation(b,v)
    swapped=check.correlation(a,v)+check.correlation(b,u)
    delta=(correct-swapped)*(-1 if reverse else 1)
    return 0 if set(a)==set(b) or abs(delta)<=1e-12 else (1 if delta>0 else -1)


def examine(history,groups=(0,1,3)):
    for block in groups:
        for offset in (0,1,4,5):
            left=8*block+offset
            right=left+2
            for arm in world.ARMS:
                for g in range(1,5):
                    keys=[world.key(j,0,'F') for j in (left,right)]+[world.key(j,g,arm) for j in (left,right)]
                    if not all(k in history for k in keys):
                        continue
                    picks=[set(history[k]['answer']['picks']) for k in keys]
                    reverse=(arm=='D' and g%2==1)
                    a,b,u,v=picks
                    margin=compare(a,b,u,v,reverse)
                    yield dict(pair=[left+1,right+1],sparse=offset>=4,arm=arm,gen=g,reverse=reverse,
                               keys=keys,distinct=a!=b,recovered=bool((a and a==u) or (b and b==v)),
                               direction=margin)


def totals(events):
    signed=Counter(r['direction'] for r in events)
    return dict(win=signed[1],loss=signed[-1],tie=signed[0],n=sum(signed.values()),
                points=signed[1]+.5*signed[0])


def table(history,groups):
    rows=list(examine(history,groups))
    lines=['| 支线 | 第 1 位 | 第 2 位 | 第 3 位 | 第 4 位 |',
           '|---|---:|---:|---:|---:|']
    for arm in world.ARMS:
        cells=[]
        for g in range(1,5):
            group=[v for v in rows if v['gen']==g and v['arm']==arm]
            t=totals(group)
            cells.append(f"{t['points']:g}/{t['n']}（{t['win']}、{t['loss']}、{t['tie']}）" if t['n'] else '—')
        lines.append('| '+arm+' | '+' | '.join(cells)+' |')
    return '\n'.join(lines)


if __name__=='__main__':
    data=book.replay()
    print(table(data,(2,)))
    print(table(data,(0,1,3)))
