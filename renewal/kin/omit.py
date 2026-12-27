"""Remove each distinct installation and all best or lower attempts. Never re-sample people."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from . import oracle as o, pages, price, ranks, readout as rr, wide, world as w
from .surface import dump,require

IDS=('03-1-DA','03-1-EB')
MODES=('all','no_final','only_final','max','lower')


def cases():
    h=pages.replay(strict=False)
    out={}
    for key in IDS:
        seq=list(reversed(ranks.query(h[key])))
        underlying=wide.observed()[key]
        seen={}
        for i,(d,y) in enumerate(seq,1):
            m=o.pack(d)
            seen.setdefault(m,[]).append(i)
            require(all(seq[k-1][1]==y for k in seen[m]),'same job different score')
        choices=dict(all=set(seen),no_final={o.pack(item[0]) for item in seq[:-1]},
                     only_final={o.pack(seq[-1][0])},max=set(underlying[-1]),lower=set(seen)-set(underlying[-1]))
        choices.update({str(idx[0]):set(seen)-{m} for m,idx in seen.items()})
        for name,kept in choices.items():
            levels=[sorted(kept&set(bucket)) for bucket in underlying if kept&set(bucket)]
            constraints=price.constraints(levels)
            # A single outcome has no ordinal restriction at all.
            if not constraints:
                constraints=[(0,0,True)]
            out[key+'-'+name]=dict(rows=constraints,kept=len(kept),
                                     omitted=[v for m,v in seen.items() if m not in kept])
    return out


@lru_cache(None)
def ways(v):
    # Independent row-by-row count by degree sequences without enumerating every graph.
    if len(v)==1:
        return (1,)
    counts=Counter()
    for bits in product((0,1),repeat=len(v)-1):
        if sum(bits)>v[0] or any(x>b for x,b in zip(bits,v[1:])):
            continue
        tail=tuple(sorted(b-x for x,b in zip(bits,v[1:])))
        for i,c in enumerate(ways(tail)):
            counts[sum(bits)+i]+=c
    return tuple(counts[k] for k in range(max(counts)+1))


def scan(entries,compiler):
    keys=sorted(entries)
    lines=[str(len(keys))]
    for k in keys:
        rows=entries[k]['rows']
        lines.append(str(len(rows)))
        lines.extend(f'{a} {b} {int(t)}' for a,b,t in rows)
    with TemporaryDirectory(prefix='omit-') as scratch:
        binary=Path(scratch)/'omit'
        subprocess.run([compiler,'-O3','-std=c++17','-Wall','-Wextra','-Werror',
                        str(w.HERE/'omit.cpp'),'-o',str(binary)],check=True)
        text=subprocess.run([str(binary)],input='\n'.join(lines)+'\n',text=True,
                            stdout=subprocess.PIPE,check=True).stdout
    result={k:[] for k in keys}
    values=text.splitlines()
    require(values.pop()==f'done {sum(ways((3,)*8))}','lost some graphs')
    for row in values:
        j,n,a,b,c,d,num=map(int,row.split())
        result[keys[j]].append([n,a,b,c,d,num])
    return result


def compatible(left,right):
    total=0
    for n,a,b,c,d,q in left:
        u=(Fraction(a,b),Fraction(c,d) if d else None)
        for m,e,f,g,h,r in right:
            if n!=m:
                continue
            v=(Fraction(e,f),Fraction(g,h) if h else None)
            if wide.overlap(u,v):
                total+=q*r
    return total


def analyze(entries,raw):
    records=[]
    profile=ways((3,)*8)
    for k in IDS:
        last=raw[k+'-only_final']
        require([s[5] for s in last]==list(profile) and profile[7]==786376,'different size profile')
        require(raw[k+'-no_final']==raw[k+'-all'],'repeated action carries a new restriction')
    comparisons={}
    for mode in MODES:
        a,b=(raw[k+'-'+mode] for k in IDS)
        comparisons[mode]=[sum(q[5] for q in a),sum(q[5] for q in b),compatible(a,b)]
    require(comparisons['all']==[2,4,1],'baseline drift')
    for i,k in enumerate(IDS):
        for key,z in entries.items():
            if not key.startswith(k+'-') or not key.split('-')[-1].isdigit():
                continue
            count=compatible(raw[key],raw[IDS[1-i]+'-all'])
            require(count>0,'lost original')
            records.append(dict(id=k,index=z['omitted'][0],n=sum(x[5] for x in raw[key]),joint=count))
    return dict(profile=profile,modes=comparisons,records=records,buckets=raw)


def note(z):
    out=['# 留下试错，还是只留最后的选择','',
         '[之前的这个问题](../../fieldnotes/173-combined.md) · [全部可行区间的计数](omit.json) · [程序](omit.py)','',
         '仍用同一对表现特殊的记录，八个口，每个口最多三线，线数未知但两人一致，价比未知但两人相同。除高低同分及需求间的对应外，不用任何数字。允许两个人的插口完全不同名。此处“最高”指这个人实际取得过的最高分，不指理论最优。','',
         f"各边独立检查 {sum(z['profile']):,} 张不超三线的图。每种线数上的图数量也用独立的逐点递推核过。组合计有序的两张图，存在任何一个共同价格就计一次。一个分数自身没有高低可比，所以只留一条得分的读者必须接受全部图。",'',
         '| 同时改变两份记录 | 第一人可能接线 | 第二人可能接线 | 同量同价组合 |',
         '|---|---:|---:|---:|']
    for k,name in [('all','全部'),('no_final','只撤去终局那一次'),('only_final','只读终局'),('max','只留得分最高的尝试'),('lower','只留较低分的尝试')]:
        a,b,c=z['modes'][k]
        out.append(f'| {name} | {a:,} | {b:,} | {c:,} |')
    out+=['','两位都曾在试算时交过最终用的方案。只撤掉终局那次不会改变约束。下面每次删去一种不同需求摆法，重复过的要同时删去。试算从 1 开始编号，最后一次为正式落定。另一份记录始终完整。','',
          '| 访问 | 同时删掉的步骤号 | 本人剩余接线 | 两人相容组合 |','|---|---|---:|---:|']
    for r in z['records']:
        ix='、'.join(map(str,r['index']))
        out.append(f"| [{r['id']}](live/{r['id']}.md) | {ix} | {r['n']:,} | {r['joint']:,} |")
    out+=['','删去操作由观察者事后完成。没有使一位参与者忘掉自己的试算重新作答。数字衡量后果记录本身能排除多少候选，无法衡量当事人的试算意图。','']
    return '\n'.join(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--scan',action='store_true')
    p.add_argument('--compiler',default='c++')
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    require(args.scan or not args.write,'no rewrite from saved values')
    items=cases()
    raw=scan(items,args.compiler) if args.scan else json.loads((w.HERE/'omit.json').read_text())['buckets']
    data=analyze(items,raw)
    print(dump(data['modes']))
    print(Counter(z['joint'] for z in data['records']))
    rr.write_files({'omit.json':dump(data)+'\n','OMIT.md':note(data)},args.write)
