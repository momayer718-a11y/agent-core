"""Partially forget which later demand uses which port. Every trial can permute its unknown set."""
from functools import lru_cache
from itertools import combinations,permutations
import json
import sys

from . import graphs as g, omit, oracle as o, pages, ranks as r, readout as rr, world as w
from .surface import dump,require


@lru_cache(None)
def aliases(job,lost):
    def shift(p):
        remap=list(range(8))
        for i,j in zip(lost,p):
            remap[i]=j
        return g.rename(job,remap)
    return sorted({shift(p) for p in permutations(lost)})


def attainable(levels,lost,pool):
    # For each fixed physical placement, carry all feasible scores at the current level.
    prior={-1:r.ALL}
    for bucket in levels:
        common=None
        for job in bucket:
            possible={}
            for new in aliases(job,lost):
                for score,mask in pool(new).items():
                    if common is None or score in common:
                        possible[score]=possible.get(score,0)|mask
            if common is None:
                common=possible
            else:
                common={v:mask & possible[v] for v,mask in common.items()
                        if mask & possible.get(v,0)}
            if not common:
                return False
        high={}
        available=0
        previous=sorted(prior,reverse=True)
        for score in sorted(common):
            while previous and previous[-1]<score:
                available|=prior[previous.pop()]
            if (good:=common[score]&available):
                high[score]=good
        if not high:
            return False
        prior=high
    return True


def all_solutions(joblist,catalog,nodes):
    rows={subset:[] for subset in nodes}
    for code in catalog:
        amounts=r.amounts(code)
        @lru_cache(maxsize=1200)
        def pool(q):
            return r.possibilities(r.prices(q,amounts))
        for lost in nodes:
            if attainable(joblist,lost,pool):
                rows[lost].append(code)
        pool.cache_clear()
    return rows


def study(t,catalog,correct):
    jobs={}
    for job,y in r.query(t):
        jobs.setdefault(y,set()).add(job)
    levels=[tuple(sorted(rows)) for y,rows in sorted(jobs.items())]
    true,=correct
    require(all_solutions(levels,catalog,[()])[()]==[true],'full result not unique')
    collected={}
    previous=set()
    for n in range(2,9):
        total=list(combinations(g.N,n))
        cases=[v for v in total if n==2 or all(q in previous for q in combinations(v,n-1))]
        if not cases:
            break
        answers=all_solutions(levels,catalog,cases)
        require(all(true in z for z in answers.values()),'eliminated truth')
        previous={k for k,v in answers.items() if len(v)==1}
        collected[str(n)]=dict(tried=len(cases),total=len(total),one=len(previous),
                               results={''.join(map(str,k)):v for k,v in answers.items()})
        if not previous:
            break
    return collected


def calculate():
    recorded=json.loads((w.HERE/'ranks.json').read_text())['visits']
    h=pages.replay(strict=False)
    catalog=sorted(o.space()['classes'])
    return {k:study(h[k],catalog,recorded[k]['rank']) for k in omit.IDS}


def report(data):
    out=['# 如果同一口的对应只剩一部分','',
         '[问题与边界](../../fieldnotes/176-two-sockets.md) · [原先完整对应](RANKS.md) · [逐项可行形状](sockets.json) · [计算](sockets.py)','',
         '只问同一对中两位各自的长记录。保留最初八口七线每口至多三线和原先的计价规则，去掉具体得分。读者只有需求的高低、平局和跨步能认出的口。每一步可以把遗忘的几个口任意换位，不能挪动其余口。每人分别从 66 种候选出发。','',
         '| 访问 | 混为一组的口数 | 全部忘法 | 显式计算 | 可唯一反推 | 其余至少两解 |',
         '|---|---:|---:|---:|---:|---:|']
    for k,items in data.items():
        for n,z in items.items():
            out.append(f"| [{k}](live/{k}.md) | {n} | {z['total']} | {z['tried']} | {z['one']} | {z['total']-z['one']} |")
    out+=['','已经不能唯一反推时，更换更大的同一组只会引入更多可能。只有所有更小子集都唯一的忘法才需显式计算。从某个大小起没有唯一解时，更大的同样没有。完整对应、只忘一个口均为唯一，因为剩余位置可由排除法确定。','',
          '## 哪一对失去对应最要紧','',
          '两个访问的 0 到 7 是分别独立替换的新编号，不表示两份经历间的同一物件。每格给出当前相容的无名形状数。','',
          '| 两个新编号 | 第一位 | 第二位 |','|---|---:|---:|']
    for pair in data[omit.IDS[0]]['2']['results']:
        values=' | '.join(str(len(q['2']['results'][pair])) for q in data.values())
        out.append(f'| {pair[0]} 与 {pair[1]} | {values} |')
    out+=['','## 检查方法','',
          '对每个可能的全局安装和每份需求，分别求在遗忘那组内部重排后可得的所有分数。同分的几份取交集，不同高低层之间要求能选出严格上升的一列。把全部全局安装并排计算，只要有一个满足就保留该形状。已用能逐项核对的小例子另行检验这个步骤。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=calculate()
    print({k:[(n,v['tried'],v['one']) for n,v in t.items()] for k,t in z.items()})
    rr.write_files({'sockets.json':dump(z)+'\n','SOCKETS.md':report(z)},'--write' in sys.argv)
