"""按下一次投递事件推进。"""
from itertools import product

ARMS = ('即时','持续','一次','互换','同延','固定')

def cases():
    yield from product((3,5,7), range(3), range(2), product((-1,0,1), repeat=5))

def arrivals(case):
    p, _, _, offsets = case
    return [list(range(0,6*p,p)), [0]+[p*k+d for k,d in enumerate(offsets,1)]]

def run(case, arm):
    a = arrivals(case)
    _, c, first, _ = case
    rows = [[],[]]  # arrival, offer, service start, return
    free = hits = 0
    while sum(map(len, rows)) < 12:
        n = list(map(len, rows))
        offer = [float('inf')]*2
        for i,k in enumerate(n):
            if k == 6:
                continue
            last = rows[i][-1][3] if k else 0
            ready = last
            if k and (arm == '持续' or arm == '一次' and k == 1):
                ready += 4
            if arm == '互换' and k == 1:
                ready = max(last,rows[1-i][0][3]+4)
            offer[i] = max(ready,a[i][k]+int(arm=='同延' or arm=='固定' and i==1))
        t = min(offer)
        free = max(free,t)
        if offer[0] == offer[1]:
            hits += 1
            free += c
            lead = (first+min(n))%2
            order = [lead,1-lead]
        else:
            order = [offer.index(t)]
        for i in order:
            rows[i].append((a[i][n[i]],t,free,free+1))
            free += 1
    return rows,hits

def costs(rows):
    return [[end-a for a,_,_,end in side] for side in rows]

def score(rows):
    return [(sum(v),max(v),sum(t>3 for t in v)) for v in costs(rows)]

def flags(rows, base):
    pairs = list(zip(score(rows),score(base)))
    harm = [any(x>y for x,y in zip(u,v)) for u,v in pairs]
    passed = not any(harm) and all(u[0]<v[0] for u,v in pairs)
    slower = any(x>y for u,v in zip(costs(rows),costs(base)) for x,y in zip(u,v))
    return [passed,*harm,any(harm),slower,passed and not slower]

def summarize():
    totals = {arm:[0]*7 for arm in ARMS}
    groups = {}
    bad = None
    for case in cases():
        results = [run(case,arm) for arm in ARMS]
        base,h = results[0]
        checks = []
        for arm,(rows,hits) in zip(ARMS,results):
            f = flags(rows,base)
            checks.append(f[0])
            totals[arm] = [x+y for x,y in zip(totals[arm],f+[hits])]
            if arm=='一次' and f[3] and bad is None:
                bad = case
        proof = checks[2] and results[2][1]<h and not checks[4]
        for group in ['全部',case[:2]]+(['同步'] if not any(case[3]) else []):
            counts = groups.setdefault(group,[0]*6)
            groups[group] = [x+y for x,y in zip(counts,[1,checks[1],checks[2],proof,
                                                         proof and checks[3],proof and checks[5]])]
    return totals,groups,bad

if __name__ == '__main__':
    print(summarize())
