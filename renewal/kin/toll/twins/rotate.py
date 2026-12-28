"""Secondary diagnostic specified in note 328 before any second shift outcomes."""
from collections import Counter
from functools import lru_cache
from itertools import permutations
import sys

from . import origins as o, world as w, successors as sc, pages, symmetry, readout as rd
from .surface import require, dump, show


@lru_cache(None)
def sweep(eligible, controls):
    """Exhaust all labelled bijections, including when several responses coincide."""
    require(len(eligible)==len(controls)==6, 'incomplete block')
    a,b=sum(eligible),sum(controls)
    hits=Counter(sum(x and y for x,y in zip(eligible,perm)) for perm in permutations(controls))
    numerator=a*b
    require(sum(hits.values())==720 and min(hits)==max(0,a+b-6) and
            max(hits)==min(a,b) and sum(k*n for k,n in hits.items())==120*numerator,
            'inclusion bound or expectation mismatch')
    actual=sum(x and y for x,y in zip(eligible,controls))
    return dict(a=a,b=b,observed=actual,low=min(hits),high=max(hits),
                fixed=a if b==6 else 0,sixths=numerator,
                counts={str(k):v for k,v in sorted(hits.items())})


def pool(block,kind,goal,arms,top):
    require(len(block)==6 and len({p['id'] for p in block})==6 and
            len({p['seed'] for p in block})==1, 'invalid block')
    def origin(p):
        if p['arm'] not in arms:
            return False
        if kind=='lock':
            return p['locked'] and p['effect']==goal
        if kind=='new':
            return p['before_unseen'] and p['effect']==goal
        require(kind=='bare','unknown criterion')
        return not p['added'] and p['current']==goal
    def take(p):
        return origin(p) and p['v']==goal and (not top or p['vtop'])
    def leave(p):
        return p['n']!=goal and (not top or p['ntop'])
    r=sweep(tuple(map(take,block)),tuple(map(leave,block)))
    return dict(**r,seed=block[0]['seed'],opportunities=sum(map(origin,block)),
                v=[p['id'] for p in block if take(p)],
                n=[p['id']+'N' for p in block if leave(p)],
                actual=[p['id'] for p in block if take(p) and leave(p)])


def gather(h,k):
    data=sc.scan(h,k)
    pairs=data['pairs']
    blocks=[]
    for seed in o.MAIN:
        block=[p for p in pairs if p['seed']==seed]
        require(len({(k[p['id']+'N']['case']['model'],show(k[p['id']+'N']['view']))
                    for p in block})==1,'not the same control')
        blocks.append(block)
    out=[]
    for kind in ('lock','new','bare'):
        for goal in 'YX':
            for arms in (w.CARRY,'FO'):
                for top in (False,True):
                    parts=[pool(sub,kind,goal,arms,top) for sub in blocks]
                    totals={key:sum(r[key] for r in parts)
                            for key in ('opportunities','a','observed','low','high','fixed','sixths')}
                    if kind=='lock':
                        prior=data['groups'][arms+'-RM'][goal]
                        require(totals['observed']==prior['both' if top else 'strict'] and
                                (not top or totals['fixed']==prior['six']), 'primary count')
                    if kind=='new':
                        old=[p for p in pairs if p['arm'] in arms and p['effect']==goal]
                        require(totals['observed']==sum(p['created_both' if top else 'created_contrast']
                                for p in old) and (not top or totals['fixed']==
                                sum(p['created_six'] for p in old)), 'unseen count')
                    out.append(dict(kind=kind,goal=goal,arms=arms,top=top,blocks=parts,**totals))
    return out


def note(data):
    out=['# 当六位撤线者重新配对','',
         '[换班前提出的问题](../../../../fieldnotes/328-rotate-the-controls.md) · [计算](rotate.py) · [每个种子的 720 种分配计数](rotate.json) · [按实际配对](SUCCESSORS.md)','',
         '每个种子有六位 N。屏幕文字和型号分配相同。固定每一位前人和留线者 V，把六位 N 和六个位置之间的对应换遍。每位 N 每次只用一次，不跨种子。FO 筛选前人且 V 随前人，N 仍来自整组六位。没有重新访问，也没有改变谁实际见到了什么。','',
         '设 a 是合条件的前人且 V 交出目标的位置数，b 是没交出目标的 N 人数。只统计两位满分时，先分别筛 V 与 N。最少 max(0, a + b − 6) 对，最多 min(a, b) 对。平均为 a × b ÷ 6。逐组穷举再相加。末列只计明确哪一条无论如何都成立，即 b 为 6 的种子里的 a 条。','']
    for tag,label,hint in [
            ('lock','前人自己做出了这份分组','前人交目标并接线只留它。原配对数与主表严格链逐一对账。'),
            ('new','在这个位置还没人交过它','历史中没交过、没试算过，前人也没提交或有效试算它，却接线让它独占。X 只可能来自 M，Y 两边都可以。'),
            ('bare','没接线也可能出现的差别','前人交出目标但没接线，V 和 N 实际看的是相同题面。只计同样的分组落差，不计入严格链。')]:
        out+=['## '+label,'',hint,'',
              '| 条件 | 目标 | 后人要求 | 前人合条件 | V 也选 | 原配对 V 选 N 不选 | 最少 | 平均 | 最多 | 指定位置不变 |',
              '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for r in data:
            if r['kind']==tag:
                out.append(rd.tab([r['arms'],r['goal'],'均满分' if r['top'] else '不限',r['opportunities'],
                                   r['a'],r['observed'],r['low'],f"{r['sixths']/6:.2f}",r['high'],r['fixed']]))
        out.append('')
    out+=['## 哪些位置随 N 的身份变化','',
          '这里只展开 FBO 且两人都满分的版本。列出满足前人和 V 条件的所有种子。括号外的前人编号可进入原始记录。b 为 0 的行在任何配法下都不能构成这样的对照。','',
          '| 条件 | 目标 | 种子 | 前人与 V 已符合 | b | 原配对 | 最少 | 最多 | 一直成立 |',
          '|---|---|---:|---|---:|---:|---:|---:|---:|']
    for r in data:
        if r['arms']==w.CARRY and r['top']:
            for q in r['blocks']:
                if q['a']:
                    out.append(rd.tab([{'lock':'本人选','new':'此前未见','bare':'没接线'}[r['kind']],
                                       r['goal'],q['seed'],'、'.join(sc.link(i,True) for i in q['v']),
                                       q['b'],q['observed'],q['low'],q['high'],q['fixed']]))
    out+=['','一张表内的上限与另一张表的上限可能需要不同的对应。平均是等权排列的算术量，不能当作模型在现实中的选择概率。前人自己选择是否接线，各组没有随机分配接线行为。','']
    return '\n'.join(out)


def files(h,k):
    data=gather(h,k)
    return {'ROTATE.md':note(data),'rotate.json':dump(data)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
