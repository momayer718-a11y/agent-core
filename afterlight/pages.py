"""Public, one-way record. A downstream sky is rebuilt from one incident only."""
import json
from . import world as w, surface
from .surface import dump, require


def live(a):
    return w.HERE/w.NAMES[a]


def title(g,t):
    if w.phase(g)==1:
        return '初生，均匀闪光'
    if w.phase(g)==4:
        return '独立施加条件 '+str(w.ROLES.index(t))
    return {'K':'保留传递','D':'等机会打乱','S':'完全打乱非空效果','B':'截断'}[t]


def page(record):
    c,info=record['case'],record['info']
    k,g,b,t=c['id'],c['gen'],c['seed'],c['task']
    p=w.parent(g,b,t)
    if p:
        link=f'前驱 [{p}]({p}.md)。本次只取经过处理的一个数值条件。'
    elif w.phase(g)==1:
        link='空白起点，没有传入前一个世界的动作。'
    else:
        link='独立探针。与该种子的第二代共用时间表与型号，未接收任何来访者的动作。'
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
    return '\n'.join(lines)+'\n'


def index(a,history):
    rows=sorted(history.values(),key=lambda r:r['info']['seq'])
    label='探索组' if a==1 else '留出组'
    lines=[f'# 余光 · {label} · 逐次访问','',f'已封存 {len(rows)}/{w.SIZE[a]}。每页均有实际题面、有效预演和终局。','',
           '[问题](../README.md) · [事前判据](../PLAN.md) · [固定分配](../orders.json)','',
           '初生后分四支继续两代，末尾的独立探针不构成第四代。空值条件记为 0。','',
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
        if g!=w.waves(a)[0]:
            links=w.advance(g,history)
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
