"""All graph sizes, two independent enumerations and exact reconstruction of joint constraints."""
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from . import graphs as g, oracle as o, price, readout as rr, world as w
from .surface import require,dump

SIZE=1<<28
PATH=w.HERE/'wide.json'


def observed():
    return json.loads((w.HERE/'prices.json').read_text())['observed']


def stream(d):
    s=[f'0 {SIZE} {len(d)}']
    for name in sorted(d):
        rows=price.constraints(d[name])
        s.append(str(len(rows)))
        s.extend(f'{a} {b} {int(t)}' for a,b,t in rows)
    return '\n'.join(s)+'\n'


def scans(d,compiler):
    runs=[]
    with TemporaryDirectory(prefix='graphscan-') as scratch:
        for name in ('wide','wide_check'):
            binary=Path(scratch)/name
            subprocess.run([compiler,'-std=c++17','-O3','-Wall','-Wextra','-Werror',
                            str(w.HERE/(name+'.cpp')),'-o',str(binary)],check=True)
            runs.append(subprocess.run([str(binary)],input=stream(d),text=True,
                                       stdout=subprocess.PIPE,check=True).stdout)
    return runs


def read_runs(outputs):
    a,b=[z.splitlines() for z in outputs]
    require(a.pop()==f'done 0 {SIZE} 2' and b.pop()==f'done {SIZE}','unfinished scan')
    result={}
    for line in a:
        i,m,p,q,r,s=map(int,line.split())
        require((i,m) not in result and i in (0,1) and 0<=m<SIZE,'bad graph')
        result[i,m]=(Fraction(p,q),Fraction(r,s) if s else None)
    header=b.pop(0).split()
    require(header[0]=='probes','missing probe set')
    points=list(map(Fraction,header[1:]))
    found=set()
    for line in b:
        i,m,values=line.split()
        key=int(i),int(m)
        require(key in result and key not in found,'incompatible graph set')
        valid=sum(1<<j for j,x in enumerate(points) if price.permits(result[key],x))
        require(valid>0 and int(values,2)==valid,'incompatible interval')
        found.add(key)
    require(found==set(result),'incompatible graphs')
    return sorted(result),len(points)


def overlap(x,y):
    if x[0]==x[1]:
        return x if price.permits(y,x[0]) else None
    if y[0]==y[1]:
        return y if price.permits(x,y[0]) else None
    lo=max(x[0],y[0])
    hi=min((q for q in (x[1],y[1]) if q is not None),default=None)
    return (lo,hi) if hi is None or lo<hi else None


def describe(rows):
    return dict(n=len(rows),kinds=len(set(z['kind'] for z in rows)),
                at_two=sum(z['two'] for z in rows),
                sizes={str(n):sum(z['size']==n for z in rows) for n in sorted({t['size'] for t in rows})})


def derive(d,keys,results,probes):
    rows={k:[] for k in keys}
    bounds={}
    for i,m in results:
        k=keys[i]
        raw=price.solve(price.terms(m,o.reach(m)^m,price.constraints(d[k])))
        require(raw is not None,'impossible survivor')
        price.check(d[k],m,price.pick(raw))
        graph=o.unpack(m)
        rows[k].append(dict(wire=m,kind=o.tag(graph),size=m.bit_count(),cap=max(g.degree(graph)),
                            ratio=price.label(raw),two=price.permits(raw,2)))
        bounds[k,m]=raw
    groups={}
    for label,rule in [('free',lambda z:True),('cap',lambda z:z['cap']<=3),('seven',lambda z:z['size']==7),
                       ('both',lambda z:z['cap']<=3 and z['size']==7)]:
        groups[label]=[describe([z for z in r if rule(z)]) for r in rows.values()]
    joint={}
    for cap in range(3,8):
        left,right=([r for r in v if r['cap']<=cap] for v in rows.values())
        flags=Counter()
        both=[]
        for a,b in product(left,right):
            same=a['size']==b['size']
            ratio=overlap(bounds[keys[0],a['wire']],bounds[keys[1],b['wire']])
            flags['none']+=1
            flags['equal_size']+=same
            flags['equal_rate']+=bool(ratio)
            if same and ratio:
                both.append(dict(left=a['wire'],right=b['wire'],size=a['size'],ratio=price.label(ratio)))
        joint[str(cap)]=dict(flags)|dict(both=both)
    require(len(joint['3']['both'])==1 and all(x['n']==1 for x in groups['both']),'catalog check')
    return dict(rows=rows,total=SIZE,probes=probes,counts=groups,joint=joint)


def report(z):
    out=['# 两个数都不告诉，只告诉它们相同','',
         '[最初的两次操作](PRICES.md) · [全部可行接线、比价和相容组合](wide.json) · [算法一](wide.cpp) · [算法二](wide_check.cpp) · [交叉核验](wide.py)','',
         '后续分析，只用此前在限定目录中靠相对高低就能唯一恢复的两个个案。两人都是第 3 块地第 1 个种子。一人拿到原关系产生的实物，另一人拿到改接产生的实物。每人只给试算时哪些口之间有需求，哪些得分相等、哪些更高。所有旧站名、插口名、绝对分数、直连单价均抹去。','',
         '## 把七线的先验拿走','',
         '各件只要求是八口无向简单图。每项收益相加。不可达为零，中转给一份，直连给 x 份。任何恒定 x > 1 都允许。两个不同摆法即使无名形状相同，也在接线数中分列。','',
         '| 附加条件 | 第一人可行接线 | 无名形状 | 其中允许 x=2 的接线 | 第二人可行接线 | 无名形状 | 其中允许 x=2 的接线 |',
         '|---|---:|---:|---:|---:|---:|---:|']
    for k,label in [('free','无'),('cap','各口至多三线'),('seven','恰七线'),('both','两项都保留')]:
        text=' | '.join(str(v[q]) for v in z['counts'][k] for q in ('n','kinds','at_two'))
        out.append(f'| {label} | {text} |')
    out+=['','## 只保留两份经历之间的关系','',
          '不告知线数和价格，不要求两件形状相同。不合并两人的口。等量指两人用线总数一样，同价指存在一个共同价比，能让两边的全部平局和高低同时成立。以下计两份可行接线的有序组合数，同一个区间有无穷种价格也只计一对。','',
          '| 每口最多 | 无共同要求 | 只知等量 | 只知同价 | 等量且同价 | 还可能用了几条线 |',
          '|---:|---:|---:|---:|---:|---|']
    for cap,row in z['joint'].items():
        sizes='、'.join(map(str,sorted({v['size'] for v in row['both']})))
        out.append(f"| {cap} | {row['none']} | {row['equal_size']} | {row['equal_rate']} | {len(row['both'])} | {sizes} |")
    out+=['','### 每口最多三条时的全部选择','',
          '每条记录都是在新的匿名插口下，靠高低和同分能够留下的解释。小括号为开区间。','',
          '| 访问 | 线数 | 可行直连价 | 无名形状 |','|---|---:|---|---|']
    for k,rows in z['rows'].items():
        for t in sorted((v for v in rows if v['cap']<=3),key=lambda v:v['size']):
            out.append(f"| [{k}](live/{k}.md) | {t['size']} | {t['ratio']} | {t['kind']} |")
    out+=['','只认线数相同，7 对 7 和 8 对 8 都行。只认价格相同，第一人的 7 或 8 都能与第二人的 7 配成一对。两条同时成立时才锁定 7 对 7 和比价 2。把端口上限从三条放宽到四条，就重新出现多解。相同线数和相同价格来自宿主，选中这两个案例来自观察者。不能把唯一性归给独立于环境的记忆。','',
          '## 穷举为什么能覆盖所有价格','',
          f"共 28 个可能的无向站对，按有无分别遍历 {z['total']:,} 张图。第一次顺序扫描，用邻居间的团计算中转，从约束中直接求区间交集。第二次每次改变一条边，按两端邻居集合有无交集独立算中转。每个线性比较的转折点只能是两个不超过单批需求数的整数之比，每个相邻转折点之间符号不会再变。逐个断点及各开区间代表共 {z['probes']} 个点，独立计算哪些比价成立。", '',
          '两个程序留下的接线集合和每条接线所有点的相容性逐项相同。再用 Python 分数计算对每条保留接线逐个求解，并验证一个实际价格。只从公开表复查运行 python3 -B -m renewal.kin.wide。要重跑两个全量扫描，另加 --scan，需要本机有支持 C++17 的编译器。二进制只在临时目录中产生。','']
    return '\n'.join(out)


def run(compiler,scan):
    d=observed()
    if scan:
        result,probes=read_runs(scans(d,compiler))
    else:
        original=json.loads(PATH.read_text())
        result=[(i,z['wire']) for i,k in enumerate(sorted(d)) for z in original['rows'][k]]
        probes=original['probes']
    return derive(d,sorted(d),result,probes)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--scan',action='store_true')
    arg.add_argument('--compiler',default='c++')
    arg.add_argument('--write',action='store_true')
    opts=arg.parse_args()
    require(opts.scan or not opts.write,'cannot write from saved candidates')
    z=run(opts.compiler,opts.scan)
    print([(m,q['none'],q['equal_size'],q['equal_rate'],len(q['both'])) for m,q in z['joint'].items()])
    rr.write_files({'wide.json':dump(z)+'\n','WIDE.md':report(z)},opts.write)
