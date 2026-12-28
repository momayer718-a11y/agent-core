"""Remove the preassigned horizontal displacement on paper. Compare next fields exactly."""
import sys
from fractions import Fraction
from functools import cache
from math import comb
from pathlib import Path

from loam.surface import require
from silt import world as rain
from . import book,world as w

OUT=Path(__file__).resolve().parent/'results'/'alignment.md'


def same_field(a,b,n=100,k=18):
    """Probability that a single uniform permutation gives the same top k in both."""
    a,b=set(a),set(b)
    require(0<=k<=n and a|b<=set(range(n)),'bad domain')
    c,u=len(a&b),len(a|b)
    narrow,wide=sorted((len(a),len(b)))
    if narrow>=k:
        return Fraction(comb(c,k),comb(u,k))
    if wide<=k:
        return Fraction(comb(n-u,n-k),comb(n-c,n-k))
    if c!=narrow:
        return Fraction(0)

    # Fix one output H between A and B. While any of H-A is outstanding,
    # the next point must come from H. Afterward only B-H can spoil the draw.
    @cache
    def ways(i,j):
        if j==0:
            return Fraction(1,comb(i+wide-k,i))
        from_a=i*ways(i-1,j) if i else 0
        return (from_a+j*ways(i,j-1))/(i+j+n-k)

    return comb(wide-narrow,k-narrow)*ways(narrow,k-narrow)


def compare(p,q,shift,s):
    a=set(p['answer']['picks'])
    b=w.shift(q['answer']['picks'],-shift)
    live=set(p['view']['fruit'])
    require(live==w.shift(q['view']['fruit'],-shift),'different starting fruits')
    left=set(rain.grow(s,1,a))
    right=set(rain.grow(s,1,b))
    common=same_field(a,b)
    require((common>0 or left!=right) and (common<1 or left==right),'impossible event')
    return dict(first=p['case']['id'],second=q['case']['id'],shift=shift,seed=s,
                sizes=(len(a),len(b)),common=len(a&b),diff=sorted(a^b),
                onfruit=len((a^b)&live),dry=len((a^b)-live),
                left=sorted(left-right),right=sorted(right-left),prob=common)


def rows(h):
    return [compare(h[w.key(s,'A')],h[w.key(s,'T')],w.condition(s)[2],s) for s in range(w.BLOCKS)]


def twins(h):
    byfield={}
    for k,v in h.items():
        byfield.setdefault(tuple(v['view']['fruit']),[]).append(k)
    repeat=sorted(sorted(z) for z in byfield.values() if len(z)>1)
    require(repeat==[['13-A','18-A'],['13-T','18-T']],'different twins')
    return [compare(h[i],h[j],0,s) for i,j in repeat for s in (12,17)]


def line(r):
    def link(k):
        return f'[{k}](../live/{k[:2]}/{k[-1]}.md)'
    prob=r['prob']
    show=str(prob) if len(str(prob))<22 else f'{float(prob):.5g}'
    return ('| '+link(r['first'])+' · '+link(r['second'])+f" | {r['seed']+1:02d} | "
            f"{r['sizes'][0]} / {r['sizes'][1]} | {r['common']} | {r['onfruit']} / {r['dry']} | "
            f"{len(r['left'])} | {show} |")


def report(h):
    require(len(h)==w.TOTAL,'unsealed study')
    data=rows(h)
    pairs=twins(h)
    same=sum(not r['diff'] for r in data)
    invisible=sum(bool(r['diff']) and not r['left'] for r in data)
    only_empty=sum(r['onfruit']==0 and r['dry']>0 for r in data)
    table=['| 真实访问 | 借用的雨序 | 两次开格 | 共有 | 差在果 / 空 | 换果数 | 所有雨序同图概率 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    out=['# 给两种动作同一场雨，差别还能看出来吗？','',
         '[事后问题](../../fieldnotes/068-rain.md) · [重复的两张地面](../../fieldnotes/064-twins.md) · [复算](../alignment.py)','',
         f'24 对里，向左移回预先指定的距离后有 {same} 对开格完全相同，{only_empty} 对差别只在没有果子的地方。'
         f'剩余 {24-same-only_empty} 对连眼前哪些果子也有分歧。用了同一场雨之后，动作有别却得到相同地面的有 {invisible} 对。','',
         '## 把两张图对齐','',
         '先将 T 的果子和真实开格同时移回 A 的位置，逐一核对果子相同。再对两份开格使用相同天气的接续第一场雨。'
         '这是场外对照，实际 T 后来在它自己的坐标里生长。差在果 / 空数两张开关图的不同位置，'
         '换果数指有多少颗得从第一张新地面挪走才变成第二张。末列另外问，换遍所有可能的共同雨序，有几成会使两张新地面一样。','',
         *table,*map(line,data),'','## 果子原本就一样的两对','',
         '这里不作平移。每对的初始果子逐格相同，计价、型号不同。借用 13 号和 18 号的接续第一场雨各算一次。'
         '四行只有四份实际选择，两场雨重复使用同一对动作。','',*table,*map(line,pairs),'']
    for r in pairs[::2]:
        x,y=(h[r[k]] for k in ('first','second'))
        tags='、'.join(f'{i:02d}' for i in r['diff']) or '无'
        a,b=[z['info']['end'] or '放弃' for z in (x,y)]
        out+=[f"- {r['first']} 为 `{a}`，{r['second']} 为 `{b}`。开关有别的位置为 {tags}。"]
    out+=['','## 怎样核对末列','',
          '把两边都开过的格数记为 c，至少一边开过的格数记为 u。','',
          '1. 两边各开至少 18 格时，只需它们并集里最早的 18 格都来自交集。同图概率为 `C(c,18)/C(u,18)`。',
          '2. 两边都不超过 18 格时，反过来看被排除的最后 82 格。把次序倒过来，在两个补集里都优先选 82 格。'
          '同图概率为 `C(100−u,82)/C(100−c,82)`。',
          '3. 一多一少时，少的一组必须包含在多的一组内。固定一个含小组、又在大组内的 18 格输出。'
          '尚未取满小组之外需要的格子时，次序中遇到任何输出外的位置都将失败。'
          '取满之后只要求剩余小组位置全都早于大组里的输出外位置。按此规则递推，乘上等可能的输出数。','',
          '代码全程用分数。很长的分数只在表内显示近似。另用五格小盘穷举所有集合对、容量和雨序检验。'
          '这些比例描述的是地面，不能当作后来者会用哪一段程序的概率。','']
    return '\n'.join(out)


if __name__=='__main__':
    body=report(book.replay())
    if '--write' in sys.argv:
        OUT.write_text(body)
    require(OUT.read_text()==body,'different comparison')
    print('verified 24 aligned pairs and two repeated fields')
