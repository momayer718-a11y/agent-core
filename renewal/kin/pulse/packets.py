"""Observer-only grouping of anonymized final actions. The decoder never sees an offer or a score."""
from collections import Counter
from itertools import product,combinations
import sys
from . import optimum as opt, results, pages, draw, world as w
from .surface import dump,require

FIRST=tuple(range(1,6))


def distance(a,b):
    return sum(abs(x-y) for x,y in zip(a,b,strict=True))//2


def flip(v):
    return ''.join(str(1-int(s)) for s in v)


def package(packets):
    # Public deterministic random order for repeatability. Returns the answer key separately.
    data=[]
    labels=[]
    for b,row in enumerate(packets,1):
        orientation=draw.shuffle(f'packets-v1:{b}',[0,1])[0]
        data.append(row[::-1] if orientation else row)
        labels.append(str(orientation))
    key=''.join(labels)
    return data,key if key[0]=='0' else flip(key)


def decode(unmarked):
    pairs={}
    for i,j in combinations(range(len(unmarked)),2):
        a,b=unmarked[i]
        c,d=unmarked[j]
        pairs[i,j]=(distance(a,c)+distance(b,d),distance(a,d)+distance(b,c))
    values={}
    for tail in product('01',repeat=len(unmarked)-1):
        order='0'+''.join(tail)
        values[order]=sum(cost[int(order[i]!=order[j])] for (i,j),cost in pairs.items())
    best=min(values.values())
    return dict(costs=values,answers=[q for q,v in values.items() if v==best],
                best=best,next=min((v for v in values.values() if v>best),default=None),
                margins={str(i+1)+'-'+str(j+1):y-x for (i,j),(x,y) in pairs.items()})


def inspect(families):
    offered,key=package(families)
    d=decode(offered)
    counts=Counter()
    for name,gap in d['margins'].items():
        i,j=[int(s)-1 for s in name.split('-')]
        val=gap if key[i]==key[j] else -gap
        counts['+' if val>0 else '-' if val<0 else '=']+=1
    pos=key in d['answers']
    status='unique' if pos and len(d['answers'])==1 else 'tied' if pos else 'reversed'
    return d|dict(input=offered,key=key,truth=d['costs'][key],outcome=status,
                  pairs=[counts[k] for k in '+=-'])


def legal(m,k):
    choices=[]
    for b in FIRST:
        d=opt.plans(b)[m]
        a,v=[d[z if z!='Y' else 'X']['forms'] for z in k]
        choices.append(list(product(a,v)))
    counts=Counter()
    for picked in product(*choices):
        ref=inspect(picked)
        counts[ref['outcome'],len(ref['answers']),tuple(ref['pairs'])]+=1
    return [dict(outcome=s,n=total,pairs=pairs,count=support)
            for (s,total,pairs),support in sorted(counts.items())]


def observed(d,m,k):
    visits=[[d.get(w.key(b,m,a)) for a in k] for b in FIRST]
    if any(None in row for row in visits):
        return None
    if any(z['shape'] is None for row in visits for z in row):
        return dict(outcome='missing')
    return inspect([[z['shape'] for z in pair] for pair in visits])


def run(h):
    seen=results.analyze(h)
    d={v['id']:v for v in seen['rows']}
    return {m+k:dict(allowed=legal(m,k),actual=observed(d,m,k)) for m in 'FC' for k in ('AB','XY')}


def note(data):
    out=['# 只凭匿名动作，能不能看出哪几份属于同一边','',
         '[提出问题时](../../../fieldnotes/190-without-key.md) · [全部输入、取向与距离](packets.json) · [盲分组](packets.py)','',
         '取第 1 至 5 组的重复，每组两个不同来源或两次共同打乱的行动。一包内先随机换序。读者只看到两份匿名配货形状，知道必须各选一个放到不同家族，不知道原来哪边叫 A。五包固定第一份朝向，共有 16 种分法。','',
         '每个家族内对所有两两距离求和，加总两个家族。取最小的全部分法，再由持有答案的观察者核验方向。两个家族整体互换不另计一解。没有从读者手里取巧地还原第一份记录属于 A 还是 B。','',
         '| 输入 | 最小距离 | 按真实来源的距离 | 最好分法数 / 16 | 来源分组 | 只看任意两包，原配更近 / 持平 / 交叉更近 |',
         '|---|---:|---:|---:|---|---:|']
    names=dict(unique='唯一达到最小',tied='并列达到最小',reversed='没有达到最小',missing='缺交件')
    for key,z in data.items():
        q=z['actual']
        if q['outcome']=='missing':
            out.append(f'| {key} | — | — | — | 缺交件 | — |')
            continue
        counts=' / '.join(map(str,q['pairs']))
        out.append(f"| {key} | {q['best']} | {q['truth']} | {len(q['answers'])} | {names[q['outcome']]} | {counts} |")
    out+=['','## 如果每个来访者都拿当时的最高分','',
          '不是对人重新抽样。各位置先列全部可能的最优形状，穷举五包的笛卡尔积。对形状计数，不按通往这一形状的不同指派数加权。','',
          '| 输入 | 最优形状组合数 | 其中每种组合的最好分法数 | 来源分组 | 原配更近 / 持平 / 交叉更近 |',
          '|---|---:|---:|---|---:|']
    for key,z in data.items():
        for r in z['allowed']:
            counts=' / '.join(map(str,r['pairs']))
            out.append(f"| {key} | {r['count']} | {r['n']} | {names[r['outcome']]} | {counts} |")
    out+=['','## 实际匿名输入','',
          '不再展示面板和货量。第一列和第二列各自内部也没有固定的来源语义。两个数字表示有两个口被使用，依此类推。','',
          '| 模式 | 包 | 第一件 | 第二件 |',
          '|---|---:|---|---|']
    for key,z in data.items():
        for i,(a,b) in enumerate(z['actual'].get('input',[]),1):
            out.append(f'| {key} | {i} | {opt.label(a)} | {opt.label(b)} |')
    out+=['','这里给了同一素材五次重复、正确的两两打包、距离定义和每包必须拆开的先验。不能推断没有分包、没有共同素材或另换计价时仍有同样结果。','']
    return '\n'.join(out)


if __name__=='__main__':
    partial='--partial' in sys.argv
    z=run(pages.replay(strict=not partial))
    print(dump({k:r['allowed'] for k,r in z.items()}))
    if not partial:
        opt.write_files({'PACKETS.md':note(z),'packets.json':dump(z)+'\n'},'--write' in sys.argv)
