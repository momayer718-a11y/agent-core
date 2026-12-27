"""Revisit the unadvertised losses with actual K actions and pre-issued controls."""
from collections import Counter
import sys
from . import pages, first, second, readout as ro, theory as th, world as w
from .surface import dump,require,show


def quad(x,a,b,c,d):
    require(a['card']==b['card'] and c['card']==d['card'],'unequal inputs')
    require(len({r['id'] for r in (a,b,c,d)})==4 and len({r['model'] for r in (a,b,c,d)})==1,
            'bad schedule')
    complete=not any(r['skipped'] for r in (a,b,c,d))
    observed=bool(a['hit'] and not d['hit'] and not d['skipped'])
    stable=complete and observed and b['hit'] and not c['hit']
    successful=all(r['top'] for r in (a,b,c,d))
    return dict(source=x['id'],seen=x['checked'],robust=x['above_all'],visits=[a,b,c,d],
                observed=observed,paired=stable,all_best=successful,strict=stable and successful,
                strict_confirmed=stable and successful and x['checked'] and x['above_all'],
                both_on=bool(a['hit'] and b['hit']),neither_off=not (c['hit'] or d['hit'] or
                        c['skipped'] or d['skipped']))


def cases(x,y):
    data,entries=second.read(x,y)
    idx={q['id']:q for q in entries}
    history=[]
    for k,r in data.items():
        if r['t']!='O' or not r['paid_group']:
            continue
        b,a=r['b'],r['a']
        four=[k,w.key(b,'Z'+a),w.key(b,'K'+a),w.key(b,'ZH')]
        require(data[four[2]]['reference'] and data[four[2]]['score']==96,'different actual K')
        if not all(i in idx for i in four):
            continue
        def read(i):
            u=idx[i]
            return dict(id=i,model=u['model'],card=show(y[i]['view']),action=u['action'],skipped=u['skip'],
                        hit=u['tests'][a]['exact'],agree=u['tests'][a]['agreement'],recipe=u['step'],
                        value=u['score'],top=u['top'],viable=u['tests'][a]['fits'])
        args=[read(i) for i in four]
        require([q['viable'] for q in args]==[True,True,False,False],'eligibility')
        history.append(quad(r,*args))
    return history


def gather(x,y):
    results=cases(x,y)
    used=Counter(q['id'] for r in results for q in r['visits'])
    require(len(results)==7 and len(used)==26 and sorted(k for k,v in used.items() if v>1)==['04-ZH','10-ZH'],
            'unexpected selection')
    return dict(results=results,uses=dict(used),
                totals={k:sum(r[k] for r in results) for k in ('observed','paired','strict','all_best',
                                                             'strict_confirmed','both_on','neither_off')})


def note(d):
    v=d['totals']
    lines=['# 七份没有高分示范的交件，分别交给四位新人','',
           '[提出的时点](../../../fieldnotes/239-four-visitors.md) · [观察程序](four.py) · [每份细节](four.json) · [事先的主读数](SECOND.md)','',
           '只有 O 条件下出现了交回原关系且少拿两分的情况。7 位都没有亲自试过更高分。只有 12-OB 可以用某个满分方案也给对应目标留住全部四对。根据这七位已经交出的动作找四个事先排定的位置。补充分析在看到 01-OA 与部分对照之后提出。','',
           'O 的后继与 ZA 或 ZB 看到完全相同的四对。高分 K 后继与 ZH 也收到相同的四对。每格先写实际终局，再写当班得分、45 对判断中与对应目标相同的个数。满分为 24，完全重现为 45。','',
           '| 第一代 | O 实际 | 原样重访 | K 实际 | H 重访 | 四人均满分 |',
           '|---|---|---|---|---|---|']
    def cell(q):
        return ro.pages_for([q['id']],2)+' '+(q['action'] or '空交')+f" · {q['value']} · {q['agree'] or '—'}"
    for r in d['results']:
        lines.append(first.tab([ro.pages_for([r['source']],1),*map(cell,r['visits']),'是' if r['all_best'] else '否']))
    lines+=['',f"在这七条路线中，O 的实际后继命中而 ZH 交其他分组有 {v['observed']} 条。两位看到 O 清单的新人都命中、两位看到 H 的新人都没命中有 {v['paired']} 条。再要求四人都满分，剩 {v['strict']} 条。若还要求最早的来访者亲自试过比终局更高的分，并排除所有不付代价也能保留机会的情形，剩 {v['strict_confirmed']} 条。",'',
            '第 4、10 号的 ZH 各参与两次，28 格只有 26 份独立答卷。没有补抽。即便同题每次都命中，也需排除固定写法和其他当场解法。此处没有将个案升级为新的主指标。','']
    return '\n'.join(lines)


def files(h1,h2):
    d=gather(h1,h2)
    return {'four.json':dump(d)+'\n','FOUR.md':note(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
