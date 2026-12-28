"""Reverse the direction of the part test. Can a proper sub-expression become a later whole?"""
import ast
import sys
from . import book,check,report,surface,traces,world
from .surface import require


def fragments(founder):
    expr=founder['info']['end']
    output={}
    if not expr:
        return output
    root=surface.parse(expr)
    whole=set(founder['answer']['picks'])
    for node in ast.walk(root):
        if node is root or not (isinstance(node,(ast.BoolOp,ast.Compare)) or
                                isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.Not)):
            continue
        cells=traces.response(node)
        if not cells or not cells<whole or len(cells)>50:
            continue
        why=[traces.influence(root,node,value,whole) for value in (0,1)]
        if not any(t and t['flipped'] for t in why):
            continue
        src=ast.get_source_segment(expr.strip(),node)
        try:
            free=set(check.independent(src,founder['view'])['picks'])
        except (ValueError,ArithmeticError):
            continue
        if free==cells:
            output.setdefault(frozenset(cells),set()).add(src)
    return {k:tuple(sorted(v)) for k,v in output.items()}


def missing(r,target):
    for a in r['tests']+[r['answer']]:
        if set(a['picks'])==target or traces.components(a.get('expr'),target)['active']:
            return False
    return True


def rectangle(points):
    if not points:
        return set()
    x,y=zip(*((p%10,p//10) for p in points))
    return {i+10*j for i in range(min(x),max(x)+1) for j in range(min(y),max(y)+1)}


def evidence(h,seeds):
    founders={}
    matches=[]
    for s in seeds:
        origin=world.key(s,0,'F')
        f=h[origin]
        parts=fragments(f)
        founders[origin]=parts
        for g in range(1,5):
            for a in world.ARMS:
                k=world.key(s,g,a)
                if k not in h:
                    continue
                r=h[k]
                target=frozenset(r['answer']['picks'])
                if target not in parts:
                    continue
                prev=h[r['case']['parent']]
                neutral=world.field(s,g,a,[])
                gain=len(target&set(r['view']['fruit']))-len(target&set(neutral))
                matches.append(dict(origin=origin,k=k,g=g,arm=a,area=len(target),
                              gap=bool(g>1 and missing(prev,target)),source=parts[target],
                              exact=r['info']['end'] in parts[target],
                              tried=any(set(x['picks'])==target for x in f['tests']),
                              box=rectangle(r['view']['fruit'])==target,gain=gain,
                              extra=len(target-set(prev['answer']['picks']))))
    return founders,matches


def section(h,seeds,label):
    require(len(h)>=17*len(seeds),'incomplete groups')
    selected=report.selected(h,seeds)
    f,m=evidence(selected,seeds)
    eligible=[k for k,x in f.items() if x]
    count=sum(map(len,f.values()))
    lines=[f'## {label}','',f'{len(seeds)} 个种子中 {len(eligible)} 个有合格片段。按开局分别去重后，共 {count} 个可比较的集合。下表按每路的全部继任访问计。','',
           '| 路 | 全部访问 | 首代有候选的访问 | 片段成为整图 | 涉及首代数 | 逐字相同 | 中间断开 | 恰好外接矩形 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        z=[v for v in m if v['arm']==a]
        lines.append(f"| {a} | {len(seeds)*4} | {len(eligible)*4} | {len(z)} | {len(set(v['origin'] for v in z))} | "
                     f"{sum(v['exact'] for v in z)} | {sum(v['gap'] for v in z)} | {sum(v['box'] for v in z)} |")
    lines+=['','### 每个首代留下了哪些可比较的片段','',
            '| 首代 | 合格子式及格数，同格合并 |','|---|---|']
    for k,parts in f.items():
        names=['、'.join(f'`{e}`' for e in expr)+f'（{len(t)}）' for t,expr in parts.items()]
        lines.append(f"| {report.line(k)} | "+'，'.join(names or ['无'])+' |')
    lines+=['','### 所有命中','']
    if not m:
        lines+=['本组没有命中。','']
        return lines
    lines+=['| 后来者 | 首代原子式 | 面积 | 原来试过整块 | 同原文 | 中间断开 | 外接矩形 | 比放弃多得果子 | 上一步没开的格数 |',
            '|---|---|---:|---|---|---|---|---:|---:|']
    for v in m:
        fields=[report.line(v['k']),'、'.join(f'`{e}`' for e in v['source']),str(v['area']),
                book.yes(v['tried']),book.yes(v['exact']),book.yes(v['gap']) if v['g']>1 else '—',
                book.yes(v['box']),str(v['gain']),str(v['extra'])]
        lines.append('| '+' | '.join(fields)+' |')
    return lines+['']


def summary(h,which='all'):
    singles={name:[(name,v)] for name,v in report.SEEDS.items() if name.startswith('group-')}
    blocks=singles.get(which,[('探索组，17 至 24 和 01 至 08 号',tuple(range(16,24))+tuple(range(8))),
                               ('后续组，09 至 16 和 25 至 32 号',tuple(range(8,16))+tuple(range(24,32)))])
    require(which in set(singles)|{'all'},'unknown split')
    lines=['# 首代的一个片段成为后来者的完整采法','',
           '[发现时的定义](../../fieldnotes/024-bud.md) · [复算代码](../buds.py)','',
           '原来试过整块指首代曾把这部分单独作为一次有效试算的开格集合。中间断开要求直接前代的全部有效试算和最终选择都没有该图或有效子式，首次继任不适用。外接矩形是当下果子的最小轴对齐矩形。多得果子只在同一天气清空直接前代的开格，再用该片段独立计算。','',
           '此处匹配的方向与原来的有效子式比较相反。使用相同图案，可能由相同的现场线索或简单的坐标分界诱发。观察者对首代搜索的候选数各不相同，这些次数用于描述。','']
    for name,seeds in blocks:
        lines+=section(h,seeds,name)
    lines+=[f'运行 `python3 -B -m loam.buds {which}` 复算。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
