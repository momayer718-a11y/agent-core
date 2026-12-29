"""Service sweeps follow the realized path. Stop scoring at the first ambiguity or error."""
from plate import ABC, ORDERS, compact, decide, hit, rows, seeds, table, wear

ARMS = ('both','in','out','dry')
MAXIMUM = 50000
HEAD = 'p H i j w'


def readout(k,h,entry,arm='both'):
    col = decide(h,entry)
    if col=='-':
        return col,None
    if arm in ('in','both'):
        h = hit(h,int(entry),k.p,k.H)
    h = wear(h,k.i)
    if arm in ('out','both'):
        h = hit(h,int(col)+3,k.p,k.H)
    return col,wear(h,k.j)


def run(k,h,order,arm):
    seen = {}
    hidden = 0
    off = '.'
    while (h,len(seen)%3) not in seen:
        n = len(seen)
        if n==MAXIMUM:
            return ('cut',n,'-','-',hidden,off,compact(h),rows(h))
        answers = rows(h)
        r = order[n%3]
        if not hidden and answers!=ABC:
            hidden = n+1
            off = answers
        c,y = readout(k,h,r,arm)
        assert c==answers[int(r)]
        if c!=r:
            return ('tie' if c=='-' else 'wrong',n,'-','-',hidden,off,compact(h),answers)
        seen[h,n%3] = n
        h = y
    at = seen[h,len(seen)%3]
    return ('ok',len(seen),at,len(seen)-at,hidden,off,compact(h),rows(h))


def route_to(parents,h):
    words = []
    while parents[h]:
        h,order = parents[h]
        words.append(order)
    return ''.join(reversed(words))


def free(k,h):
    visited = {h:None}
    rounds = [h]
    for start in rounds:
        for order in ORDERS:
            x = start
            for j,r in enumerate(order):
                c,y = readout(k,x,r)
                if c!=r:
                    return ('tie' if c=='-' else 'wrong',len(visited),
                            route_to(visited,start)+order[:j+1],compact(x),rows(x))
                x = y
            if x not in visited:
                if len(visited)>=MAXIMUM:
                    return ('cut',len(visited),'.','.','.')
                visited[x] = start,order
                rounds.append(x)
    return ('ok',len(visited),'.','.','.')


def tables():
    fixed,arbitrary = [],[]
    for k in seeds():
        h = k.ready()
        assert rows(h)==ABC
        best = None
        for arm in ARMS:
            for order in ORDERS:
                x = run(k,h,order,arm)
                fixed.append((*k,arm,order,*x))
                if arm=='both' and x[0] in ('wrong','tie'):
                    n = x[1]+1
                    if not best or len(best[2])>n:
                        best = ('fixed',0,(order*(1+n//3))[:n],x[-2],x[-1])
        arbitrary.append((*k,*(best or free(k,h))))
    assert len(fixed)==36720 and len(arbitrary)==1530
    return {'orders.tsv':table(HEAD+' arm order status steps start period firstOff vector end last',fixed),
            'arbitrary.tsv':table(HEAD+' status states witness end last',arbitrary)}
