"""Exact minimum number of distinct attempts for the joint ordinal problem."""
from itertools import product
import argparse
import json

from . import omit, price, readout as rr, wide, world as w
from .surface import require,dump


def options():
    single=json.loads((w.HERE/'omit.json').read_text())['records']
    previous=omit.cases()
    original=wide.observed()
    variants={}
    data={}
    for k in omit.IDS:
        indices=[r['index'][0] for r in single if r['id']==k]
        free=[r['index'][0] for r in single if r['id']==k and r['joint']==1]
        allsteps={a for bucket in original[k] for a in bucket}
        drop={}
        for i in free:
            remaining={a for a,b,_ in previous[k+'-'+str(i)]['rows']}|{b for a,b,_ in previous[k+'-'+str(i)]['rows']}
            step,=allsteps-remaining
            drop[i]=step
        names=[]
        for mask in range(1<<len(free)):
            cut=[v for i,v in enumerate(free) if mask>>i&1]
            hidden={drop[i] for i in cut}
            sub=[sorted(set(bucket)-hidden) for bucket in original[k] if set(bucket)-hidden]
            name=k+'-'+str(mask)
            data[name]=dict(cut=cut,kept=[z for z in indices if z not in cut],
                            rows=price.constraints(sub))
            names.append(name)
        variants[k]=names
    return data,variants


def solve(data,variants,buckets):
    pairs=[]
    for a,b in product(*(variants[k] for k in omit.IDS)):
        joint=omit.compatible(buckets[a],buckets[b])
        require(joint>0,'true pair excluded')
        kept=sum(len(data[k]['kept']) for k in (a,b))
        pairs.append(dict(a=data[a]['cut'],b=data[b]['cut'],joint=joint,kept=kept))
    pairs.sort(key=lambda q:(q['kept'],q['a'],q['b']))
    m=min(q['kept'] for q in pairs if q['joint']==1)
    best=[v for v in pairs if v['kept']==m and v['joint']==1]
    # Removing further observations cannot remove a previously compatible pair of graphs.
    for lo,hi in product(pairs,repeat=2):
        if all(set(lo[k])<=set(hi[k]) for k in ('a','b')):
            require(lo['joint']<=hi['joint'],'deletion removed a solution')
    return dict(solutions=pairs,minimum=m,best=best,proof=buckets)


def report(z):
    def drop(v):
        return '、'.join(map(str,v)) if v else '无'
    out=['# 要唯一反推这两件事，最少得留下几次不同的尝试','',
         '[每步单独删除](OMIT.md) · [全部区间证据](minimal_trace.json) · [最小性核验](minimal_trace.py)','',
         '约束与单独删除时一致，每口最多三线，只知道两人线数相等和价比相同，保留各自需求间的同口对应、各次得分的高低与平局。抹去绝对得分、插口名、重复操作和时间顺序。','',
         '21 个不同尝试，单独删其中 15 个的任何一个都已经有不止一套可能。再删别的尝试，每一个原有解释仍然符合剩余记录。因此任何保留唯一性的方案都必须留着这 15 个。只需穷举另外 6 个的 64 种取舍。每个取舍重新检查两个人各自全部可行接线和恒定价比区间，按线数及相容价格组合。','',
         f"精确下界为 **{z['minimum']} 个不同尝试**，共有 {len(z['best'])} 种取得这个下界的办法。下界仅针对从这两份已发生的记录里删除步骤。另选试算不受此约束。",'',
         '| 剩余尝试总数 | 子集数 | 仍有唯一解 | 最少候选对 | 最多候选对 |',
         '|---:|---:|---:|---:|---:|']
    for n in sorted({v['kept'] for v in z['solutions']}):
        q=[v['joint'] for v in z['solutions'] if v['kept']==n]
        out.append(f'| {n} | {len(q)} | {q.count(1)} | {min(q)} | {max(q)} |')
    out+=['','## 所有六十四种可能','',
          '序号从 1 算起，用首次尝试的编号代替重复动作。两份终局都是先前已有的摆法。','',
          '| 留下总数 | 第一人删去 | 第二人删去 | 共同可行接线对 |',
          '|---:|---|---|---:|']
    for v in z['solutions']:
        out.append(f"| {v['kept']} | {drop(v['a'])} | {drop(v['b'])} | {v['joint']} |")
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--scan',action='store_true')
    p.add_argument('--write',action='store_true')
    p.add_argument('--compiler',default='c++')
    args=p.parse_args()
    require(args.scan or not args.write,'cannot write from prior result')
    data,variants=options()
    buckets=omit.scan(data,args.compiler) if args.scan else json.loads((w.HERE/'minimal_trace.json').read_text())['proof']
    z=solve(data,variants,buckets)
    print(z['minimum'],z['best'],z['solutions'][0])
    rr.write_files({'minimal_trace.json':dump(z)+'\n','MINIMAL_TRACE.md':report(z)},args.write)
