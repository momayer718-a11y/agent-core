"""按单位时间推进，独立检查生成范围、每笔服务、计数及解析例。"""
import hashlib
from pathlib import Path
from itertools import product
from collections import defaultdict
import queueing as q

assert __debug__
assert hashlib.sha256(Path(__file__).with_name('PLAN.md').read_bytes()).hexdigest() == '53bf0a066d90d0fd94fe823010dce187e78406c4a6d0784fc2b3506d69d65d61'


def replay(jobs, mode, rev=False):
    n = len(jobs)
    due = []
    for i, (a,p,s) in enumerate(jobs):
        prior = [v for _,v,k in jobs[:i] if k == s]
        wait = 0
        if type(mode) == tuple:
            if p == mode[0]:
                wait = mode[1]
        elif mode == 'uniform' or (p >= 5 and
              (mode == 'current' or (mode == 'history' and prior[-1:] == [1]))):
            wait = 2
        due.append(a+wait)
    todo = [p for _,p,_ in jobs]
    t = 0
    line = []
    flow = [0]*n
    ids = range(n-1,-1,-1) if rev else range(n)
    while any(todo):
        line.extend(i for i in ids if due[i] == t)
        if line:
            j = line[0]
            todo[j] -= 1
            if todo[j] == 0:
                flow[line.pop(0)] = t+1-jobs[j][0]
        t += 1
    rows = []
    for side in (0,1):
        ix = [i for i in ids if jobs[i][2] == side]
        times = [flow[i] for i in ix]
        gate = sum(due[i]-jobs[i][0] for i in ix)
        inside = sum(times)-gate-sum(jobs[i][1] for i in ix)
        assert inside >= 0
        rows.append([sum(times),max(times),sum(f>=6 for f in times),gate,inside])
    result = flow, rows, t, len(set(due)) == n
    assert result == q.run(jobs,mode,rev)
    return result


def cases():
    for a in range(1,11):
        for b in range(a+1,12):
            for c in range(b+1,13):
                for sides in product(range(2),repeat=4):
                    if sum(sides) != 2:
                        continue
                    for ps in product([5,1],repeat=4):
                        k = {4:'1',20:'5'}.get(sum(ps),'mixed')
                        for r in ['uniform','current','history']:
                            yield (k,r),tuple(zip([0,a,b,c],ps,sides)),r
    for d,s,p in product(range(11),range(1,9),range(2,10)):
        if s < p:
            yield ('mirror','vary'),((0,p,0),(1,s,1),(20,p,1),(21,s,0)),(p,d)


def evaluate(jobs,r):
    f,old,end,_ = replay(jobs,'now')
    first = replay(jobs,r)
    result = [True]*4
    for g,new,finish,_ in [first] if first[3] else [first,replay(jobs,r,True)]:
        wins = min(old[i][0]-new[i][0] for i in range(2)) > 0
        safe = max(g)<=max(f) and finish<=end and all(
            new[i][j]<=old[i][j] for i in range(2) for j in (1,2))
        same = max(y-x for x,y in zip(f,g))<=0
        result = [a and b for a,b in zip(result,[wins,wins and safe,same,same and wins])]
    return first[3], [1]+list(map(int,result))


counts = defaultdict(lambda:[[0]*5,[0]*5])
remaining = set(q.grid())
for case in cases():
    remaining.remove(case)
    key,jobs,r = case
    unique,values = evaluate(jobs,r)
    for row in counts[key][:1+unique]:
        for i,v in enumerate(values):
            row[i] += v
assert not remaining and counts == q.tally()
for k in sorted(counts):
    print(k,counts[k])
for jobs in (q.mirror(),q.demo()):
    for r in ('now','current','history','uniform'):
        print(r,replay(jobs,r))
# 解析构造的单个代入检查，不计入事前样本
example = ((0,1,0),(1,4,1),(2,5,0),(3,1,1),(5,5,1),(6,1,0),(8,4,0),(9,4,1))
assert replay(example,'now')[0] == [1,4,8,8,11,11,13,16]
for r in ('current','history'):
    assert evaluate(example,r) == (True,[1,1,1,0,0])
    assert replay(example,r)[0] == [1,4,9,3,12,6,13,16]
    print(r,replay(example,'now'),replay(example,r))
print('OK')
