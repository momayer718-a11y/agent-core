"""Post-hoc local interventions. Hold the weather and test rule fixed, remove one action."""
from . import book,check,world,report
from .surface import require
import sys


def points(expr,view):
    if not expr:
        return (0,0)
    a=check.independent(expr,view)
    require(len(a['picks'])<=50,'not a legal final action')
    return a['n'],a['score']


def measure(k,h):
    r=h[k]
    c=r['case']
    s,g,a=c['seed'],c['gen'],c['arm']
    require(g>0,'only a successor has a counterfactual predecessor')
    founder=h[world.key(s,0,'F')]
    parent=h[c['parent']]
    ground=r['view']
    erased=world.view(c,[])
    require(erased==check.rebuild(c,[]),'erased field difference')
    f=founder['info']['end']
    score=lambda e:points(e,ground)
    n,x=score(f)
    m,y=points(f,erased)
    gain=n-m
    require(x-y==gain*(11 if c['cost'] else 1),'incorrect score normalization')
    require(a not in 'RS' or (ground==erased and gain==0),'control contamination')
    require(a!='P' or g>1 or gain>=0,'benefit at initial priority')
    require(a!='D' or g>1 or gain<=0,'cost at initial deprioritization')
    fruit=set(ground['fruit'])
    require(n==len(fruit&set(founder['answer']['picks'])),'replay disagrees')
    ceiling=min(50,len(fruit))*(10 if c['cost'] else 1)
    actual=r['answer']['score']
    require(x<=ceiling and actual<=ceiling,'impossible score')
    options=[t['score'] for t in r['tests'] if len(t['picks'])<=50]+[actual,0]
    hidden=(g>1 and report.without_piece(parent,set(founder['answer']['picks'])))
    return dict(k=k,arm=a,g=g,s=s,fruit=n,neutral=m,gain=gain,
                founder=x,erased=y,actual=actual,missed=max(options)-actual,
                oldmax=bool(f and x==ceiling),nowmax=actual==ceiling,ceiling=ceiling,
                same=r['same'],hidden=hidden,alive=bool(founder['answer']['picks']),
                changed=len(fruit-set(erased['fruit'])),positive=gain>0)


def analyze(h,which):
    chosen=report.selected(h,report.SEEDS[which])
    return [measure(k,chosen) for k,r in sorted(chosen.items()) if r['case']['gen']]


def counts(group):
    return [sum(v['gain']>0 for v in group),sum(v['gain']<0 for v in group),
            sum(v['gain']==0 for v in group)]


def fmt(items):
    return ' / '.join(map(str,items))


def sheet(h,which):
    rows=analyze(h,which)
    lines=['# 首代的采法，在后来者的地上能得几分？','',
           f'[同一组的整图结果]({which}.md) · [为什么要换掉直接前代](../ADVANTAGE.md)','',
           f'事后诊断，{len(rows)} 次后继。每个种子出现 16 次。先用首代原程序在实际地面计算，再只把直接前代换成放弃，用同一天气重新生长，计算相同程序。果数差不受空采计价单位影响。','',
           '| 线 | 首代程序多采 / 少采 / 相同 | 平均多采 | 首代分数高于 / 低于 / 等于实选 | 首代可得满分 | 满分却未重写 | 实际重写 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        for g in range(1,5):
            z=[v for v in rows if v['arm']==a and v['g']==g]
            gap=[v['founder']-v['actual'] for v in z]
            relative=[sum(d>0 for d in gap),sum(d<0 for d in gap),gap.count(0)]
            tag=f'{a}{g}'
            avg=sum(v['gain'] for v in z)/len(z)
            lines.append(f"| {tag} | {fmt(counts(z))} | {avg:+.3f} | {fmt(relative)} | "
                         f"{sum(v['oldmax'] for v in z)} | {sum(v['oldmax'] and not v['same'] for v in z)} | {sum(v['same'] for v in z)} |")
    lines+=['','“满分”只在达到容量与果子数给出的绝对上界时记一次。没达到这个上界，不能推出可行程序里一定还有更好的。','',
            '## 上一位的有效试算和最终选择都没有重现整图或有效子式','',
            '| 路，限第 2 至第 4 步 | 上一步无形 | 首代多采 / 少采 / 相同 | 多采且本步整图回来 | 本步完整回来 |',
            '|---|---:|---:|---:|---:|']
    for a in world.ARMS:
        z=[v for v in rows if v['arm']==a and v['hidden'] and v['alive']]
        lines.append(f"| {a} | {len(z)} | {fmt(counts(z))} | {sum(v['positive'] and v['same'] for v in z)} | {sum(v['same'] for v in z)} |")
    lines+=['','后代重复使用同一个首代图。表格用于找反例，不把这些次数当作独立的统计检验。','',
            '## 可行的本地试算','']
    lost=[v for v in rows if v['missed']]
    lines+=[f"有 {len(lost)} 次最终分数低于本人有效且未超量的试算或放弃中的最好分数。超量试算没有参与比较。",'',
            '## 每一次回放','',
            '换果是清空直接前代开格会替换的果子数。实际盘、清空盘两栏均运行首代程序。最后一列只和访客自己的可行试算及放弃比较。','',
            '| 访问 | 换果 | 首代多采 | 实际盘首代分 | 清空盘首代分 | 当事者实得 | 分数上界 | 与自己可行选择的差 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for v in rows:
        lines.append(f"| {report.line(v['k'])} | {v['changed']} | {v['gain']:+d} | {v['founder']} | {v['erased']} | {v['actual']} | {v['ceiling']} | {v['missed']} |")
    lines+=['',f'在根目录运行 `python3 -B -m loam.advantage {which}`。不向场内提供原式或重放分数。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(sheet(book.replay(),sys.argv[1]),end='')
