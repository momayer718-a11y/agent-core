"""Observer-only alternatives. Same fruit identities and immediate pay, different empty cells."""
from fractions import Fraction
from functools import lru_cache
import sys
from . import book,check,world,report,surface
from .empty import fmt,signs
from .surface import require

EARLY=tuple(range(16,24))+tuple(range(8))
LATE=tuple(range(8,16))+tuple(range(24,32))
POOLS={'early':EARLY,'late':LATE}
TAGS={'tried':'自己试过','letter':'一字改动','peer':'外地短式'}


def variants(expr):
    if not expr:
        return
    for j,c in enumerate(expr):
        for a in ('0123456789' if c.isdigit() else 'y' if c=='x' else 'x' if c=='y' else ''):
            if a!=c:
                yield expr[:j]+a+expr[j+1:]


@lru_cache(maxsize=4096)
def allowed(expr):
    try:
        cells=frozenset(surface.select(expr))
        return cells if len(cells)<=50 else None
    except (ValueError, ArithmeticError, RecursionError, SyntaxError):
        return None


def alternatives(r,options):
    fruit=set(r['view']['fruit'])
    current=frozenset(r['answer']['picks'])
    out={}
    for other in sorted(set(s for s in options if s)):
        mask=allowed(other)
        if mask is None or mask==current or len(mask)!=len(current) or mask&fruit!=current&fruit:
            continue
        why,_,result=surface.step(r['view'],['end',other])
        require(why=='take' and set(result['picks'])==mask and
                result['score']==r['answer']['score']==check.independent(other,r['view'])['score'],
                'alternative must have same score and satisfy gate')
        out.setdefault(mask,other)
    return out


def sources(h,seeds):
    pool={}
    for s in seeds:
        keys=[world.key(s,0,'F')]+[world.key(s,1,a) for a in world.ARMS]
        pool[s]=[h[k]['info']['end'] for k in keys if h[k]['info']['end']]
    return pool


def compute(h,seeds):
    pool=sources(h,seeds)
    data=[]
    for s in seeds:
        f=set(h[world.key(s,0,'F')]['answer']['picks'])
        for a in 'PD':
            k=world.key(s,1,a)
            later=world.key(s,2,a)
            r=h[k]
            expr=r['info']['end'] or ''
            n=len(expr.replace(' ',''))
            opts={'tried':(t['expr'] for t in r['tests']),'letter':variants(expr),
                  'peer':(e for i in seeds if i!=s for e in pool[i] if len(e.replace(' ',''))<=n)}
            actual=set(h[later]['view']['fruit'])
            require(actual==set(world.field(s,2,a,r['answer']['picks'])),'different actual crop')
            for kind,values in opts.items():
                results=[]
                for mask,other in alternatives(r,values).items():
                    after=set(world.field(s,2,a,mask))
                    delta=len(f&actual)-len(f&after)
                    changed=len(after-actual)
                    require(abs(delta)<=changed,'too many changed harvests')
                    results.append((other,changed,delta))
                data.append(dict(key=k,later=later,actual=expr,arm=a,kind=kind,results=results,
                                 delta=Fraction(sum(t[2] for t in results),len(results)) if results else None))
    return data


def summary(h,which):
    rows=compute(h,POOLS[which])
    name='先看的 16 块' if which=='early' else '另 16 块'
    lines=['# 等收获、等面积、合法的替代动作 · '+name,'',
           '[查找范围](../../fieldnotes/030-written.md) · [计算和校验](../alternatives.py) · [等量任意换位](../empty.py)','',
           '本页计算第二位的地。只把第一位的真实动作换成当时同样可提交、得到同一批果子、开格数量也相同的替代式。首代程序在实际地面的收获，减去它在替代地面的收获，正值表示真实开格更有利。','',
           '| 路 | 来源 | 有合法替代的访问 | 替代开格总数 | 实际优 / 差 / 同 | 各访问差值的平均 | 有几种替代会让地面变化 |',
           '|---|---|---:|---:|---:|---:|---:|']
    for a in 'PD':
        for kind,label in TAGS.items():
            sub=[v for v in rows if v['arm']==a and v['kind']==kind]
            d=[v['delta'] for v in sub if v['delta'] is not None]
            total=sum(len(v['results']) for v in sub)
            changes=sum(j>0 for v in sub for _,j,_ in v['results'])
            lines.append(f"| {a} | {label} | {len(d)} / {len(sub)} | {total} | {signs(d)} | "
                         f"{fmt(sum(d)/len(d)) if d else '无可比项'} | {changes} |")
    lines+=['','“替代开格总数”按不同开格集合计数，同一访问同一来源内去重。先按访问求平均，每次有替代的访问只算一份。表格不把无替代的访问记作 0。不同行可能重叠。','',
            '## 所有符合条件的替代','',
            '| 实际访问 | 后代 | 来源 | 实际原式 | 合法替代 | 换果数 | 首代收益差，按果数 |',
            '|---|---|---|---|---|---:|---:|']
    if not any(v['results'] for v in rows):
        lines.append('| 无 | — | — | — | — | — | — |')
    for v in rows:
        for alt,m,d in v['results']:
            lines.append(f"| {report.line(v['key'])} | {report.line(v['later'])} | {TAGS[v['kind']]} | "
                         f"`{v['actual']}` | `{alt}` | {m} | {d:+d} |")
    lines+=['','换一个字符是场外穷举。外地短式是在其他合成盘实际提交、在这里也可用的式子。二者均未在本次行动中展示给来访者。没有搜遍所有合法程序。','',
            f'运行 `python3 -B -m loam.alternatives {which}` 可复算。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
