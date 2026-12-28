"""Public, single-visit diagnostic. No successor is installed."""
import json
from . import world as w
from .. import surface
from ..surface import dump, require


def live(a):
    return w.HERE/w.NAMES[a]


def title(g,t):
    return '顺序 '+t


def page(record):
    c,info=record['case'],record['info']
    k,g,b,t=c['id'],c['gen'],c['seed'],c['task']
    plan=w.experiment(b)
    link='独立测试。十二处满分时刻，另两种显示顺序各有一位新人。'
    lines=[f'# {k} · {title(g,t)}','',f"本组封存序号 {info['seq']}。分配型号 {c['model']}。"+link,
           '','[本组记录](README.md) · [事前方案](../PLAN.md)','','## 访客实际看到的闪光','',
           '```text',surface.show(c['view']),'```','',
           '| 行动 | 气息 | 落点 | 暗砂 |','|---|---|---:|---:|']
    for i,test in enumerate([*record['tests'],record['answer']]):
        label='落定' if i==len(record['tests']) else f'预演 {i+1}'
        word=('/'.join(test['picks']) or '放弃')
        lines.append(f"| {label} | {word} | {test['parts'][0] if test['parts'] else '—'} | {test['score']} |")
    lines+=['',f"读取 {info['see']} 次，拒绝 {info['reject']} 次。",'','```json',dump(info),'```','',
            '## 仅观察者可见','',f"入射条件 {c['incident']}。"]
    act=w.action(record)
    if act is not None:
        row,ch=act
        lines.append(f"响应行 {row}，末端作用 {ch}。")
    else:
        lines.append('未选择任何落点。')
    following=w.consequence(record)
    if following:
        lines+=['','下一代实际采用的条件为 '+'、'.join(f'{arm} {e}' for arm,e in following.items())+'。']
    else:
        lines+=['','该位置没有后继访客。']
    lines+=['',f"本组三项对应时刻 {plan['trio']}。本份在首位显示 {plan['trio'][w.TRIALS.index(t)]}。",
            f"若重算同一动作，K 给 {w.core.transmit(b,act,'K')}，D 给 {w.core.transmit(b,act,'D')}。"]
    return '\n'.join(lines)+'\n'


def index(a,history):
    rows=sorted(history.values(),key=lambda r:r['info']['seq'])
    label='独立换序测试'
    lines=[f'# 余光 · {label} · 逐次访问','',f'已封存 {len(rows)}/{w.SIZE[a]}。每页均有实际题面、有效预演和终局。','',
           '[问题](../README.md) · [事前判据](../PLAN.md) · [固定分配](../orders.json)','',
           '每组三个互不相识的来访者。每份只变更三处的显示次序，不派后代。','',
           '| 序 | 记录 | 条件 | 型号 | 入射 | 气息 | 落点 | 暗砂 |','|---:|---|---|---|---:|---|---:|---:|']
    for r in rows:
        c,a0=r['case'],r['answer']
        g,t,k=c['gen'],c['task'],c['id']
        lines.append(f"| {r['info']['seq']} | [{k}]({k}.md) | {title(g,t)} | {c['model']} | {c['incident']} | "
                     f"{r['info']['end'] or '放弃'} | {a0['parts'][0] if a0['parts'] else '—'} | {a0['score']} |")
    return '\n'.join(lines)+'\n'


def incoming(a,stores=None):
    return w.initial(a)


def replay(a,strict=True,stores=None):
    base=live(a) if stores is None else stores[a]
    history={}
    links=incoming(a,stores)
    for g in w.waves(a):
        complete=True
        low=len(history)
        for c in w.wave(g,links):
            k=c['id']
            path=base/(k+'.md')
            if not path.exists():
                complete=False
                continue
            raw=path.read_text()
            info=json.loads(raw.split('```json\n')[1].split('\n```')[0])
            rec=w.derive(c,info)
            require(info['seq']>low and raw==page(rec),'altered record '+k)
            history[k]=rec
        if not complete:
            break
    require(not strict or len(history)==w.SIZE[a],'incomplete shift')
    require(sorted(r['info']['seq'] for r in history.values())==list(range(1,len(history)+1))
            and {p.stem for p in base.glob('*.md')}==set(history)|{'README'},'index')
    require((base/'README.md').read_text()==index(a,history),'incorrect public index')
    return history


if __name__=='__main__':
    for block in w.STAGES:
        print('verified',block,len(replay(block)))
