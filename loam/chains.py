"""Post-hoc check for adjacent conditions flattened by the syntax parser."""
import ast
import copy
import sys
from . import book,report,surface,traces,world
from .surface import require


def flattened(op,node):
    if isinstance(node,ast.BoolOp) and type(node.op) is type(op):
        return [x for child in node.values for x in flattened(op,child)]
    return [node]


def spans(expr):
    if not expr:
        return []
    root=surface.parse(expr)
    hit=traces.response(root)
    out=[]
    seen=set()
    for node in ast.walk(root):
        if not isinstance(node,ast.BoolOp):
            continue
        seq=flattened(node.op,node)
        rebuilt=ast.BoolOp(op=node.op,values=seq)
        require(traces.response(rebuilt)==traces.response(node),'associativity mismatch')
        for i in range(len(seq)-1):
            for j in range(i+2,len(seq)+1):
                if node is root and i==0 and j==len(seq):
                    continue
                key=(seq[i].col_offset,seq[j-1].end_col_offset)
                if key in seen:
                    continue
                seen.add(key)
                block=ast.BoolOp(op=node.op,values=seq[i:j])
                grouped=ast.BoolOp(op=node.op,values=seq[:i]+[block]+seq[j:])
                trial=copy.deepcopy(root,{id(node):grouped})
                require(traces.response(trial)==hit,'grouping changed actual choices')
                target=traces.response(block)
                if not target:
                    continue
                changes=[traces.influence(trial,block,x,hit) for x in (0,1)]
                if any(t and t['flipped'] for t in changes):
                    out.append((frozenset(target),ast.unparse(block),changes))
    return out


def inspect(h,seeds):
    """Predecessors include the founder and each directly intervening visitor."""
    found=[]
    opportunities=0
    for s in seeds:
        f=h[world.key(s,0,'F')]
        for a in world.ARMS:
            for g in range(1,5):
                k=world.key(s,g,a)
                if k not in h:
                    continue
                r=h[k]
                expr=r['info']['end']
                more=spans(expr)
                prev=h[r['case']['parent']]
                for j,src in enumerate([f] if g==1 else [f,prev]):
                    tgt=set(src['answer']['picks'])
                    if not tgt or tgt==set(r['answer']['picks']):
                        continue
                    if traces.components(expr,tgt)['active']:
                        continue
                    opportunities+=1
                    matches=[(span,flip) for cells,span,flip in more if cells==tgt]
                    if matches:
                        found.append((k,src['case']['id'],matches[0]))
    return opportunities,found


def summary(h,which):
    seeds=report.SEEDS[which]
    h=report.selected(h,seeds)
    n,events=inspect(h,seeds)
    lines=['# 缺少括号会藏起哪些条件？','',
           '[最初发现](../../fieldnotes/031-flat.md) · [复核程序](../chains.py)','',
           '对每个末式，只在同一串逻辑且或同一串逻辑或里，保持次序给连续两项及以上补分组。每次重组都要在 100 格上验证不改变结果。再把组内条件替换成假、真，确认至少一个开关真的改变。先剔除整图相同或既有有效子式已命中的配对。','',
           '参照取首代以及直接前代。第一个继任者的二者为同一人，只计一次。后续可能指向同样的图形，表内分别标明。只检查最终程序，不重算主检验。','',
           f'共 {n} 次剩余程序与参照之间的比较，补回 {len(events)} 个匹配，来自 {len(set(k for k,_,_ in events))} 份当前行动。分组表达式由解释器重新排版，可与链接中当初提交的原文对读。','']
    if events:
        lines+=['| 末式 | 参照 | 连续逻辑条件 | 替换成假后开几格 | 替换成真后开几格 |','|---|---|---|---:|---:|']
        for k,p,(span,flips) in events:
            a,b=[t['area'] if t is not None else '无定义' for t in flips]
            lines.append(f'| {report.line(k)} | {report.line(p)} | `{span}` | {a} | {b} |')
        lines+=['']
    lines+=[f'从根目录运行 `python3 -B -m loam.chains {which}` 可复算。补充办法仍不搜索条件重排、代数等价或非连续子集。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
