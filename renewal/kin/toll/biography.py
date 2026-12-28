"""Leave the visible traces and scores fixed, and replace just the first partition."""
from collections import Counter
import sys

from . import authorship as au, first, pages, theory as th, world as w, surface
from .surface import dump,require
from .yesterday import digits


def possibilities(k,r):
    b=r['case']['seed']
    lay=w.layout(b)
    v=r['view']
    chosen=r['answer']['picks']
    if not chosen:
        return []
    suffix=' '.join(chosen[1:])
    local=not suffix or bool(v['options'][suffix][0])
    real=w.outcome(b,r)
    candidates=[]
    for z in th.CELLS:
        text=(w.displayed(b,1,z)+' '+suffix).strip()
        score=surface.evaluate(v,text)['score']
        if score!=r['answer']['score']:
            continue
        emitted=w.trace(z,lay['rotors'][1]) if local else lay['base']
        if emitted==real:
            candidates.append(z)
    require(w.decode(k,r) in candidates,'actual action ruled out')
    return candidates


def gather(x,y,last=None):
    rows=[]
    for k in au.KEYS:
        b=int(k[:2])
        a=au.find(k,x,y)
        old,now=a['x'],a['y']
        options=possibilities(k,x[k])
        different=old is not None and now is not None and old!=now
        changed=different and now in options
        alone=a['common']==(now,)
        if changed and a['local']:
            require(now in a['precise'],'different print')
        def as_first(z):
            return w.displayed(b,1,z) if z else None
        entry=dict(id=k,first=digits(b,old),second=digits(b,now),real=as_first(old),
                   as_first=as_first(now),score=x[k]['answer']['score'],local=a['local'],
                   distinct=len(options),options=options,different=different,alone=alone,
                   twin=changed,strong=changed and a['local'] and alone)
        if last is not None:
            for p in 'PU':
                key=k+p
                require(last[key]['view']['contacts']==w.print_edges(a['N'],w.layout(b)['names'][3]),
                        'wrong final panel')
                entry[p]=now is not None and w.decode(key,last[key])==now
        rows.append(entry)
    groups={}
    for t in ('K','C'):
        group=[r for r in rows if r['id'][3]==t]
        metrics={k:sum(r[k] for r in group) for k in ('local','different','twin','strong')}
        metrics.update(n=len(group),options=dict(Counter(r['distinct'] for r in group)),
                       ambiguous=sum(r['distinct']>1 for r in group))
        if last is not None:
            for p in 'PU':
                metrics[p]=[r['id'] for r in group if r['strong'] and r[p]]
        groups[t]=metrics
    return dict(groups=groups,rows=rows)


def note(d):
    lines=['# 只遮住第一份分组，还能分清它什么时候出现吗','',
           '[看到 07-KB 后的问题](../../../fieldnotes/273-impossible-biography.md) · [全部 72 份和替代分组](biography.json) · [计算](biography.py) · [只用两张清单](AUTHORS.md)','',
           '这是看到第三代第 94 份之后的补充检查。只遮住第一代的终局分组。保留其得分、使用的工艺、面板、试算和两台转盘。对第一代合法分组逐一重新计分并压痕，询问除了真实答案，还有哪些能给出相同得分和完全相同的第一张清单。第二代的题面、动作、得分、留下的第二张清单和第三代的实际交件均不动。','',
           '| 来源 | 路线数 | 按槽留痕 | 第一代有多解 | 第二代实际改过分组 | 可换成第二代分组 | 还要求按槽且两表唯一 | 其中 P 实际重现 | 其中 U 实际重现 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,r in d['groups'].items():
        lines.append(first.tab([name]+[r[k] for k in ('n','local','ambiguous','different','twin','strong')]+
                               [len(r['P']),len(r['U'])]))
    lines+=['','“可换成第二代分组”限定前两代实际分组不同。把第一代换成第二代的分组，同分、同工艺还能给出完全相同的清单。进一步要求第一代按槽留痕，且两张清单共同支持的分组恰好只有第二代那一种。最后两列只计满足这些要求的路线。C 的全体工艺本身忽略分组，不能由它推断起源。','',
            '## 哪些位置可以把新分组写回过去','',
            '| 路线 | 实际首班 | 可替换成 | 同一分数 | 换成数字看首班 | 第二班 | 按槽且两表唯一 | P 重现第二班 | U 重现第二班 |',
            '|---|---|---|---:|---|---|---|---|---|']
    for r in d['rows']:
        if r['twin']:
            k=r['id']
            lines.append(first.tab([f'[{k}](first/{k}.md)',r['real'],r['as_first'],r['score'],r['first'],
                                    f"[{r['second']}](second/{k}.md)",'是' if r['strong'] else '否']+
                                   ['['+('是' if r[p] else '否')+'](third/'+k+p+'.md)' for p in 'PU']))
    lines+=['','为可比较，首班两列统一写含内部第一个工件的一侧。若有工艺字母，两边固定为同一字母。数字则写含 0 的一侧。替代无需是当事人曾经试过的方案。','',
            '这检验的是能否从留下的材料唯一反推来源。真实交件保存在实验记录里，能够核对真相。不能因为另一个分组符合所有留下的分数和清单，就把那次未发生的行动算成真实，或说两者被选中的概率相同。','']
    return '\n'.join(lines)


def files(h1,h2,h3):
    d=gather(h1,h2,h3)
    return {'biography.json':dump(d)+'\n','BIOGRAPHY.md':note(d)}


if __name__=='__main__':
    if '--before' in sys.argv:
        print(dump(gather(pages.replay(1),pages.replay(2))['groups']))
    else:
        th.save(files(*(pages.replay(g) for g in w.STAGES)),'--write' in sys.argv)
