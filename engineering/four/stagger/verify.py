"""逐拍独立模拟，累计未完工单面积，核对逐件事件与报告。"""
from pathlib import Path
from hashlib import sha256
from itertools import product
from collections import Counter
import stagger as s

root = Path(__file__).resolve().parent
digest = '0503951a161c1329aa56b0aff1999e6131fd8f9230e700144c36c730abcfe145'
assert sha256((root/'PLAN.md').read_bytes()).hexdigest()==digest
assert s.ARMS == ('即时','持续','一次','互换','同延','固定')

def replay(case,m):
    p,c,b,d = case
    due = [[j*p+i*x for j,x in enumerate((0,)+d)] for i in (0,1)]
    done = [[],[]]
    cool = [0,0]
    busy = [False,False]
    area = [0,0]
    queue = []
    lost = ties = 0
    for t in range(120):
        fresh = []
        for i in (0,1):
            j = len(done[i])
            area[i] += sum(x<=t for x in due[i][j:])
            if m==3 and j==1 and not done[1-i]:
                continue
            if j==6 or busy[i] or cool[i]>t:
                continue
            if t-due[i][j] >= int(m==4 or (m==5 and i==1)):
                fresh.append((i,j,t))
                busy[i] = True
        if len(fresh)==2:
            assert not queue
            if (min(x[1] for x in fresh)+b)%2:
                fresh.reverse()
            lost = c
            ties += 1
        queue.extend(fresh)
        if lost:
            lost -= 1
        elif queue:
            i,j,start = queue.pop(0)
            done[i].append((due[i][j],start,t,t+1))
            busy[i] = False
            if m==1 or (m==2 and not j):
                cool[i] = t+5
            if m==3 and not j:
                cool[1-i] = t+5
            if len(done[0])+len(done[1])==12:
                break
    else:
        raise AssertionError('未清空')
    assert (done,ties)==s.run(case,s.ARMS[m])
    v = [[x[3]-x[0] for x in side] for side in done]
    assert list(map(sum,v))==area
    return v,area,ties,[side[1][1] for side in done]

def verdict(res,ref):
    v,a,h,_ = res
    w,b = ref[:2]
    hurt = []
    for i in (0,1):
        hurt.append(a[i]>b[i] or max(v[i])>max(w[i]) or
                    len([x for x in v[i] if x>=4])>len([x for x in w[i] if x>=4]))
    ok = not any(hurt) and a[0]<b[0] and a[1]<b[1]
    slow = any(x>y for x,y in zip(v[0]+v[1],w[0]+w[1]))
    return ok,*hurt,any(hurt),slow,ok and not slow,h

def line(name,values):
    return '|'+str(name)+'|'+'|'.join(map(str,values))+'|'

def check():
    expected = list(product([3,5,7],[0,1,2],[0,1],product([-1,0,1],repeat=5)))
    assert len(expected)==4374 and list(s.cases())==expected
    totals = [Counter() for _ in range(6)]
    groups = {}
    bad = None
    examples = []
    for z in expected:
        r = [replay(z,m) for m in range(6)]
        f = [verdict(x,r[0]) for x in r]
        for i,row in enumerate(f):
            totals[i].update(dict(enumerate(row)))
        if f[2][3] and bad is None:
            bad = z
        evidence = f[2][0] and r[2][2]<r[0][2] and not f[4][0]
        if evidence:
            assert z[:2]==(7,2) and z[3][0]==0
        for key in ('全部',z[:2],'同步' if z[3]==(0,)*5 else None):
            if key is not None:
                groups.setdefault(key,Counter()).update(dict(enumerate(
                    [1,f[1][0],f[2][0],evidence,evidence and f[3][0],evidence and f[5][0]])))
        if z==bad or (z[2:]==(0,(0,)*5) and z[:2] in [(7,2),(5,1),(5,0)]):
            for m,(v,a,h,o) in enumerate(r[:4]):
                examples.append(line(f'{z[0]}/{z[1]}'+(' 提前' if z==bad else ' 同步'),
                                     [s.ARMS[m],*o,h,*a]))
    assert bad==(3,0,0,(-1,)*5) and len(examples)==16
    t = {name:[row[j] for j in range(7)] for name,row in zip(s.ARMS,totals)}
    g = {k:[row[j] for j in range(6)] for k,row in groups.items()}
    assert (t,g,bad)==s.summarize()
    lines = [line(k,v) for k,v in t.items()]+[line(k if isinstance(k,str) else '%d/%d'%k,v)
                                             for k,v in g.items()]+examples
    report = (root/'REPORT.md').read_text(encoding='utf8')
    actual = [x for x in report.splitlines() if x.startswith('|') and x.split('|')[1]
              not in ('方案','分组','例') and not x.startswith('|---')]
    assert sorted(actual)==sorted(lines) and digest in report
    print('通过 · 4374 场 × 6 臂 × 12 单 · 计划、逐拍积压、逐件事件、判据、分组及示例')
if __name__ == '__main__':
    check()
