"""Separate input identifiability, model choice and the observer's private ordering."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import permutations
from math import comb, factorial, log2
import sys
from . import world as w, theory as th
from .surface import dump,require


def inverse(rotor):
    choices=defaultdict(list)
    for z in th.CELLS:
        choices[w.trace(z,rotor)].append(z)
    return dict(choices)


def potential():
    # Independently count orders on a single tray and interleave two disjoint trays.
    tray=Counter(tuple(sorted(tuple(sorted(seq[i:i+2])) for i in (0,2))) for seq in permutations(range(5)))
    require(len(tray)==15 and set(tray.values())=={8},'order count')
    within=8**2*comb(10,5)
    outer=2**4*factorial(4)*factorial(2)
    marks=set(th.all_matchings())
    require(len(marks)==4725 and within*225==outer*4725==factorial(10),'order space')
    possible=Counter()
    for mark in marks:
        valid=th.candidates(mark)
        possible.update(valid)
        require(len(valid)==6 and len(valid)*within==126*outer,'different marginal likelihood')
    require(set(possible)==set(th.CELLS) and set(possible.values())=={225},'impossible parent')
    ways=inverse(w.ALL)
    pools=Counter(map(len,ways.values()))
    parents={n:n*v for n,v in pools.items()}
    require(sum(parents.values())==126 and set(ways)<=marks,'bad partition')
    examples=[]
    for n in sorted(pools):
        edges,origin=next((k,v) for k,v in ways.items() if len(v)==n)
        examples.append(dict(n=n,rotor=w.ALL,edges=edges,parents=origin,unknown=th.candidates(edges)))
    cases=[]
    for b in w.SEEDS:
        l=w.layout(b)
        for g in (1,2):
            pre=inverse(l['rotors'][g])
            require(Counter(map(len,pre.values()))==pools,'depends on order')
            for label,v in zip('ABHWX',('source','moved','ref','alternative','base'),strict=True):
                edges=l['base' if g==1 else 'exit3'] if label=='X' else w.trace(l[v],l['rotors'][g])
                orig=pre.get(edges,[])
                require(label=='X' or l[v] in orig,'own history impossible')
                cases.append(dict(b=b,stage=g,label=label,edges=edges,known=len(orig),parents=orig))
    return dict(order_shuffles=factorial(10),within=within,outer=outer,marks=len(marks),
                p_blind=str(Fraction(6*within,126*factorial(10))),
                p_global=str(Fraction(outer,factorial(10))),distinct=len(ways),
                informed_success=str(Fraction(len(ways),126)),size=pools,origins=parents,
                entropy_blind=round(log2(21),6),
                entropy_informed=round(sum(n*log2(126/n)/126 for n in map(len,ways.values())),6),
                examples=examples,settings=cases)


def observed(g,h):
    rows=[]
    require(g in (1,2),'no outgoing information at the end')
    for key,r in sorted(h.items()):
        b=r['case']['seed']
        require(r['case']['gen']==g,'generation')
        lay=w.layout(b)
        z=w.decode(key,r)
        inside=z is not None and (g==2 or not r['view']['options'] or r['answer']['picks'][1]==lay['mode'])
        edges=w.outcome(b,r)
        pre=inverse(lay['rotors'][g]).get(edges,[])
        require(not inside or z in pre,'incompatible')
        rows.append(dict(key=key,inside=inside,edges=edges,possible=len(pre),previous=z,
                         same_mark=[v for v in pre if v!=z]))
    return rows


def note(d):
    c=d['settings']
    a=Counter(t['known'] for t in c if t['stage']==1 and t['label'] in 'AB')
    x=Counter(t['known'] for t in c if t['stage']==1 and t['label']=='X')
    require(a=={1:6,2:20,3:1,4:9} and x=={0:18},'sample changed')
    eg=d['examples'][-1]
    def show(g):
        return ''.join(str(t) for t in g)
    one='、'.join(show(z) for z in eg['edges'])
    parents='、'.join(show(z) for z in eg['parents'])
    lines=['# 一张清单能携带旧分组的信息，也能和纯随机完全同分布','',
           '[提出问题时的记录](../../../fieldnotes/210-blind-rotor.md) · [枚举程序](inverse.py) · [所有配置及反例](inverse.json) · [实际实验方案](PLAN.md)','',
           '以下是固定装置的数学检查。先验和掌握哪些信息直接决定结果。两种机制完全同分布的结论只适用于下面的均匀假设。','',
           '## 没见过上一班，也看不到转盘','',
           '设上一班的无方向五五分组在 126 种里等可能，转盘次序也独立均匀。把任何具体清单记作 M。','',
           '一种世界先有分组，各槽保留两对。对任一允许的 M，每边有 8 个顺序留下那两对，两个槽又有 252 种交错方式。在 10! 种次序里，一共有 8 × 8 × 252 = 16,128 种。每个分组能留下 225 张清单。每张清单恰好有六种可能的父分组。','',
           '另一种世界忽略分组，直接从全部工件里抽四对。任何 M 有四对的排列、每对的正反和最后两件的正反，共 4! × 16 × 2 = 768 种顺序。','',
           '~~~text',
           'P(M | 先分组再留痕) = 6 × 16128 / (126 × 10!) = 1 / 4725',
           'P(M | 忽略分组)     = 768 / 10!               = 1 / 4725',
           '~~~','',
           '逐张验证全部 4,725 张清单。两种世界即使给同样多的样本，只要每次都把未知分组与转盘独立重抽，单靠这些清单也区分不了机制。若固定同一段历史再多次抽取，就不能沿用这个结论。','',
           '但在第一个世界，知道 M 能把分组从 126 种缩至 6 种，带来 log₂(21) 约 4.39 比特的信息。在第二个世界，M 对原分组给出 0 比特。可携带信息与能从清单判定它有来历，可以有完全不同的答案。','',
           '## 给观察者额外的转盘顺序','',
           '仍假设槽内接触。固定任一转盘，相当于给工件换名。逐一跑完 126 种分组，得到 61 张不同的清单。','',
           '| 给定顺序后可能的父分组数 | 不同清单数 | 涉及父分组数 |','|---:|---:|---:|']
    for n in sorted(d['size']):
        lines.append(f"| {n} | {d['size'][n]} | {d['origins'][n]} |")
    lines+=['','只有 22/126 个分组可以唯一倒推。对其余 104 个，总有另一种分法会留下逐对相同的接触。若允许在有歧义时猜一个，均匀先验下能达到的正确率是 61/126。仅给清单则是 1/6。','',
            f"例如先后次序 0123456789，压出 {one}。即使知道次序，{parents} 这六个分组都能留下这一模一样的四对。每串只写含 0 的一侧。",'',
            '## 在本次 18 个配置上','',
            '把两种目标各压一次，共 36 次。知道槽内顺序后，6 次歧义消失，20 次留两个可能，1 次留三个，9 次留四个。另取 18 张全体压痕，都没有任何五五分能在对应的槽内顺序下生成它们。','',
            '观察者若拿到了后台次序，就能在这一批里区分这两种来源。新访客没有它。不能把这项能力算在他们身上。实际的第一代选择也不必均匀，多个条件还复用了同一顺序。','']
    return '\n'.join(lines)


def files():
    v=potential()
    return {'inverse.json':dump(v)+'\n','INVERSE.md':note(v)}


if __name__=='__main__':
    th.save(files(),'--write' in sys.argv)
