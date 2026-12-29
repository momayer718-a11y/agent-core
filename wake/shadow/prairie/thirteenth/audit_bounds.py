"""Check every flow certificate and solve again as a minimum assignment."""
from collections import Counter, defaultdict
from csv import DictReader

from audit_panels import check, decode, ints
from audit_records import ALPHABET, chart, population


def assignment(cost):
    """Minimum sum of one cell from every row and column."""
    n = len(cost)
    row = [0]*(n+1)
    col = [0]*(n+1)
    matching = [0]*(n+1)
    for i in range(1,n+1):
        matching[0] = i
        used = {0}
        prev = [0]*(n+1)
        delta = [float('inf')]*(n+1)
        current = 0
        while True:
            r = matching[current]
            best = float('inf')
            for j in range(1,n+1):
                if j in used:
                    continue
                slack = cost[r-1][j-1]-row[r]-col[j]
                if slack<delta[j]:
                    delta[j] = slack
                    prev[j] = current
                if delta[j]<best:
                    best = delta[j]
                    choice = j
            for j in range(n+1):
                if j in used:
                    row[matching[j]] += best
                    col[j] -= best
                else:
                    delta[j] -= best
            current = choice
            if not matching[current]:
                break
            used.add(current)
        while current:
            matching[current] = matching[prev[current]]
            current = prev[current]
    return sum(cost[matching[j]-1][j-1] for j in range(1,n+1))


def distances(n,arcs):
    # Node 2i represents a departing slot, 2i+1 an arriving slot.
    v = range(2*n)
    d = [[0 if a==b else 10**6 for b in v] for a in v]
    for i,j in arcs:
        d[2*i][2*j+1] = 0
    for i in range(n):
        d[2*i+1][2*i] = 1
    for k in v:
        for a in v:
            for b in v:
                d[a][b] = min(d[a][b],d[a][k]+d[k][b])
    return d


def parse(r,key):
    return list(map(int,r[key].split('.')))


def certificate(n,arcs,d,r):
    s,t,extra = ints(r,'first last extra')
    m = len(arcs)
    check((s==t==-1) or (0<=s<m and 0<=t<m and s!=t),'end events')
    z = parse(r,'flow')
    price = parse(r,'potential')
    check(len(z)==m+n and min(z)>=0 and sum(z[m:])==extra and len(price)==2*n,'integer flow')
    check(all(price[a]<=price[n+b] for a,b in arcs),'potential on buttons')
    supplies,needs = [],[]
    lower = 0
    for i in range(n):
        arriving = [k for k,(_,b) in enumerate(arcs) if b==i]
        departing = [k for k,(a,_) in enumerate(arcs) if a==i]
        turns = len(arriving)+len(departing)-1+z[m+i]
        check(sum(1+z[k]+int(k==s) for k in arriving)==turns,'left degrees')
        check(sum(1+z[k]+int(k==t) for k in departing)==turns,'right degrees')
        check(price[n+i]-price[i]<=1,'potential on local arc')
        for node,amount,p in ((2*i,len(arriving)-1-int(t in departing),price[i]),
                              (2*i+1,1-len(departing)+int(s in arriving),price[n+i])):
            lower += amount*p
            if amount>0:
                supplies.extend([node]*amount)
            if amount<0:
                needs.extend([node]*(-amount))
    check(len(supplies)==len(needs) and lower==extra,'dual lower bound')
    matrix = [[d[u][v] for v in needs] for u in supplies]
    check(assignment(matrix)==extra,'assignment optimum')
    return None if s<0 else (arcs[s][1],arcs[t][0])


def tiny(n,arcs):
    # No flow assumptions. Breadth-first search over the last event and the
    # full endpoint partition, started once for each possible first event.
    best = closed = 10**6
    for first in range(len(arcs)):
        root = tuple(range(2*len(arcs)))
        queue = [(first,root,1)]
        visited = {(first,root)}
        for prev,labels,steps in queue:
            if len(set(labels))==n:
                best = min(best,steps)
                if first==prev:
                    closed = min(closed,steps)
                    break
            for nxt,(src,dst) in enumerate(arcs):
                if src!=arcs[prev][1]:
                    continue
                i,j = sorted((labels[2*prev+1],labels[2*nxt]))
                current = tuple(i if k==j else k for k in labels)
                if (nxt,current) not in visited:
                    visited.add((nxt,current))
                    queue.append((nxt,current,steps+1))
    return best,closed


def verify(data):
    modes = defaultdict(list)
    for r in DictReader(data['bounds']):
        modes[int(r['j'])].append(r)
    totals = Counter()
    for j,((n,code),rec,sample) in enumerate(zip(population(data),DictReader(data['shortest']),
                                                DictReader(data['walks']),strict=True)):
        arcs = decode(n,code)
        m = len(arcs)
        base = 2*m-n+1
        check(rec['code']==code and ints(rec,'j n m floor')==(j,n,m,base),'record panel')
        d = distances(n,arcs)
        expected = {(a[1],b[0]) for a in arcs for b in arcs if a!=b}|{None}
        costs = {}
        rows = modes.pop(j)
        for candidate in rows:
            tag = certificate(n,arcs,d,candidate)
            costs[tag] = base+int(candidate['extra'])
        check(expected==costs.keys() and len(rows)==len(expected),'missing boundary classes')
        best,closed = min(costs.values()),costs[None]
        check((best,closed)==ints(rec,'shortest closed'),'wrong minima')
        if n==3:
            check(tiny(n,arcs)==(best,closed),'direct small search')
        for field,needed in [('short_log',best),('closed_log',closed)]:
            log = [ALPHABET.index(y) for y in rec[field]]
            check(len(log)==needed and set(log)==set(range(m)),'bad event set')
            check(all(arcs[a][1]==arcs[b][0] for a,b in zip(log,log[1:])),'impossible trace')
            check(chart(m,log)[0]==n,'evidence incomplete')
            if field=='closed_log' or rec['first']=='-1':
                check(log[0]==log[-1],'different end letters')
            else:
                check((log[0],log[-1])==ints(rec,'first last'),'incorrect end letters')
        check(int(sample['best'])>=best,'faster than the lower bound')
        totals.update({'cases':len(rows),'open':int(best==base),'closed':int(closed==base),
                       'free_helps':int(best<closed)})
    check(not modes and totals==Counter(cases=4896,open=118,closed=111,free_helps=35),
          'bound coverage')
    print('All 4,896 bounds matched independent assignments. Replayed 292 shortest logs.',flush=True)
