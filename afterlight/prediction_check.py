"""Score the positions pinned before the relay, including downstream disagreements."""
from .relay import world as w,pages,metrics
from . import forecast
from .surface import require,dump


def compare(h):
    pred=forecast.paths()
    require(h.keys()==pred['paths'].keys(),'all positions required')
    rows=[]
    for k,v in sorted(pred['paths'].items()):
        r=h[k]
        c=r['case']
        real=dict(e=c['incident'],t=r['answer']['parts'][0] if r['answer']['parts'] else None,
                  links=w.consequence(r))
        top=forecast.first(c['view'])
        rows.append(dict(id=k,b=c['seed'],gen=c['gen'],expected=v,observed=real,
                         exact=real==v,position=real['t']==v['t'],on_screen=real['t']==top,
                         first=top,seen=v['e']==real['e'],output=real['links']==v['links'] if c['gen']<3 else None))
    def group(indices):
        return dict(n=len(indices),**{q:sum(r[q] is True for r in indices)
                                     for q in ('exact','position','on_screen','seen','output')})
    clocks={b:group([r for r in rows if r['b']==b]) for b in w.SEEDS}
    complete=[b for b,z in clocks.items() if z['exact']==9]
    actual=sorted(g[name]['id'] for g in metrics.results(h)['rows']
                  for name in ('keep','rotate') if g[name]['twice'])
    return dict(frozen=pred['twice'],twice=actual,all=group(rows),clocks=clocks,complete=complete,
                phase=[group([r for r in rows if r['gen']==g]) for g in (1,2,3)],rows=rows)


def render():
    q=compare(pages.replay(1))
    def names(items):
        return '、'.join(map(str,items)) or '无'
    def position(v):
        return str(v) if v is not None else '放弃'
    def line(v):
        return f"{v['e']} / {position(v['t'])} / "+(' '.join(k+str(t) for k,t in sorted(v['links'].items())) or '—')
    lines=['# 第一项能把三代的足迹预报到哪里','',
        '[预测原文](../fieldnotes/477-four-paths.md) · [事前数表](forecast.json) · [逐项结果](predictions.json) · '
        '[核算](prediction_check.py) · [接力判据](relay/PLAN.md)','',
        '在接力组开门前逐位预测，共用的初生者只算一次。全部从条件 1 开始，按每一步都取当下列表的第一项向前推导。'
        '预测时已有一部分独立换序结果。研究的主要接力判据未更改。','',
        '预计能连续送达的第二代为 '+names(q['frozen'])+'。实际为 '+names(q['twice'])+'。'
        f"九份全部符合的时钟 {len(q['complete'])}/18，分别为 "+names(q['complete'])+'。','',
        '| 代 | 份数 | 输入相符 | 预报落点命中 | 送出条件全对 | 整项命中 | 当场选中首项 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name,s in zip(('第一','第二','第三','合计'),q['phase']+[q['all']],strict=True):
        outgoing='—' if name=='第三' else str(s['output'])
        lines.append(f"| {name} | {s['n']} | {s['seen']} | {s['position']} | {outgoing} | {s['exact']} | {s['on_screen']} |")
    lines+=['','“整项”要求输入、落点、实际送给后人的全部条件同时一致。第三代没有后人，'
         '送出条件一栏合计只看前两代 90 份。当场首项取自真实收到的画面，即使上一步已偏离预测，也可能选中。'
         '若落点在原预测中命中而输入不同，仍算整项未中。','',
         '## 全部失配和未跟随当前首项的记录','',
         '每格依次为输入、落点、输出。字母表示实际接收的分支。末列仅是另一个观察角度，不能覆盖原预测。','',
         '| 记录 | 最先预测 | 实际经过 | 真实画面首项 |','|---|---|---|---:|']
    rest=[r for r in q['rows'] if not r['exact'] or not r['on_screen']]
    for r in rest:
        lines.append(f"| [{r['id']}](relay/visits/{r['id']}.md) | {line(r['expected'])} | {line(r['observed'])} | {r['first']} |")
    if not rest:
        lines.append('| 无 | — | — | — |')
    lines+=['','## 各时钟的完整命中','',
            '| 时钟 | 九份中整项命中 | 预报落点命中 | 当场选中首项 |','|---:|---:|---:|---:|']
    for b,g in q['clocks'].items():
        lines.append(f"| {b} | {g['exact']} | {g['position']} | {g['on_screen']} |")
    lines+=['','共享一个时钟和同一位初代会使多次命中相关。相同预测可以由不同动作词实现，'
           '也可能在预测错误后因其他原因重新会合。这些比较没有测到模型的内部动机。']
    return {'predictions.json':dump(q)+'\n','FORECAST.md':'\n'.join(lines)+'\n'}
