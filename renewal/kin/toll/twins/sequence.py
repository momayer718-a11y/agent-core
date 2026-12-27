"""Which visitor pages were already in the public commit chain at each field note?"""
import re
import sys
from . import history, world as w
from .surface import require

NOTES=re.compile(r'fieldnotes/(\d{3})-[a-z-]+\.md')
VISITS=re.compile(re.escape(history.PREFIX)+r'(work|next)/(\d{2}-[A-Z]+)\.md')


def entries(changes):
    total=[0,0]
    notes=[]
    added=set()
    seen=set()
    for sha,edits in changes.items():
        matches=[(op,VISITS.fullmatch(name),NOTES.fullmatch(name),name)
                 for op,name in (line.split('\t') for line in edits)]
        per_commit=sum(bool(v) for op,v,m,p in matches)
        if per_commit:
            require(per_commit==1 and not any(m for op,v,m,p in matches),'mixed commit')
        for op,visit,number,path in matches:
            if visit:
                index=int(visit[1]=='next')
                require(op=='A' and path not in seen and (not index or total[0]==w.SIZE[1]),
                        'invalid chronology')
                seen.add(path)
                total[index]+=1
            if number:
                n=int(number[1])
                require((op=='A' and n not in added) or (op=='M' and n in added),'note history')
                added.add(n)
                notes.append(dict(sha=sha,op=op,path=path,n=n,one=total[0],two=total[1]))
        if total[1]==w.SIZE[2]:
            break
    return notes,tuple(total)


def validate(notes,counts,strict):
    numbers=[r['n'] for r in notes if r['op']=='A']
    require(numbers==list(range(281,281+len(numbers))),'nonsequential record')
    if strict:
        require(counts==(336,252),'partial history')
    items={(r['n'],r['op']):(r['one'],r['two']) for r in notes}
    checks={(283,'A'):(0,0),(283,'M'):(0,0),(285,'A'):(0,0),
            (291,'A'):(38,0),(302,'A'):(114,0),(328,'A'):(302,0),
            (331,'A'):(336,0),(332,'A'):(336,7),(335,'A'):(336,36),
            (338,'A'):(336,64),(340,'A'):(336,83)}
    require(checks.items()<=items.items(),'recording cut changed')


def report(partial=False):
    head=history.git('rev-parse','HEAD').strip()
    rows,totals=entries(history.log(head))
    validate(rows,totals,not partial)
    out=['# 每一条现场笔记落库时，已经有多少份交件','',
         '[所有笔记](../../../../fieldnotes/README.md) · [复算程序](sequence.py) · [逐次交件与当时的索引](history.py)','',
         '按分支中每次提交的父子顺序数。只统计这一轮从 281 到第二班最后一份交件入库以前的笔记。下面两列人数是该笔记之前已经单独提交的实访页数。链接指向当时的版本，包括更正之前的初稿。','',
         '这些顺序不依赖本机时钟。发布队列可以落后于封存，写笔记期间也会有新提交。它们能说明哪些判断已经写进了版本历史，不能证明观察者在那一刻看到了什么。Git 提交与远端确认是不同事件。','',
         '- 283 的初稿写反了一条支持 Y 和一条两解都破坏的线。更正时两班均为零。285 是入场前的执行界面和验证。',
         '- 291 的排序办法和 302 的后段预期分别在首班 38、114 份之后。328 加记六位 N 重新对应。331 才是把首班实际终局带入 252 个预测，彼时第二班为零。',
         '- 332 的同图前人比较、335 的旧错追平检查都是换班中途追加。335 的版本在第二班第 36 份后。涉及九张图的首个 V 是 [08-RFV](next/08-RFV.md) 第 43 份。[05-MOV](next/05-MOV.md) 是第 57 份。338 解释这次交件，340 留下与它写法相同的撤线反例。','',
         '| 笔记 | 首班 | 换班 | 当时的版本 |','|---|---:|---:|---|']
    for r in rows:
        sha,path=r['sha'],r['path']
        title=history.git('show',sha+':'+path).splitlines()[0]
        require(title.startswith('# '+str(r['n'])+' '),'wrong title')
        prefix='更正　' if r['op']=='M' else ''
        link='https://github.com/momayer718-a11y/agent-core/blob/'+sha+'/'+path
        out.append(f"| {prefix}[{title[2:]}](../../../../{path}) | {r['one']} | {r['two']} | [{sha[:8]}]({link}) |")
    return '\n'.join(out+[''])


def verify(write=False):
    file=w.HERE/'TIMELINE.md'
    md=report()
    if write:
        with file.open('x') as f:
            f.write(md)
    require(file.read_text()==md,'timeline report')


if __name__=='__main__':
    verify('--write' in sys.argv)
