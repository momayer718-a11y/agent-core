"""Regenerate each public panel from its predecessor's physical wire, and nothing else."""
import json
from . import world as w, surface
from .surface import dump,require

SHIFT={1:'第 1–4 代',2:'第 5–8 代',3:'第 9–12 代',4:'第 13 代'}
PRICE={'F':'免费','P':'收费'}
MODE={'W':'当前入口，开始计分','E':'入口清空，开始计分',
      'N':'当前入口，保持无收益','Z':'入口清空，保持无收益'}


def live(a):
    return w.HERE/w.NAMES[a]


def title(t):
    if t[0]=='L':
        return '装回起点 '+t[1]+'，开始计分'
    label=PRICE[t[0]]+'线，起点 '+t[1]
    return label+('，'+MODE[t[-1]] if len(t)==3 else '')


def mark(b,e):
    return f"{e or '空'} ({w.effect(b,e)})"


def previous(c):
    b,t,g=c['seed'],c['task'],c['gen']
    if g==1 or t[0]=='L':
        origin=w.row(b)['start'][t[1]]['source']
        return (f'取自上轮 [{origin}](../../work/{origin}.md) 的出口。'
                if origin else '由装置补造相反的起点。')
    k=w.key(g-1,b,t[:2])
    folder=w.NAMES[w.stage(g-1)]
    return f'从 [{k}](../{folder}/{k}.md) 分支。'+('此处抹去入口。' if t[-1] in 'EZ' else '只带过一个出口状态。')


def page(record):
    c,info=record['case'],record['info']
    g,b,t=c['gen'],c['seed'],c['task']
    origin=w.start(b,t[1])
    before=w.decode(b,g,c['view']['input'])
    zone,edge=w.answers(c,record['answer'])
    out=[f"# {c['id']} · 第 {g} 代 · {title(t)}",'',
         f"本班封存序号 {info['seq']}。分配型号 `{c['model']}`。"+previous(c),'',
         '[本班全部访问](README.md) · [事前方案](../PLAN.md)','',
         '## 实际面板','','```text',surface.show(record['view']),'```','',
         '| 步骤 | 提交 | 得分 |','|---|---|---:|']
    for i,test in enumerate(record['tests'],1):
        out.append(f"| 试算 {i} | `{test['expr']}` | {test['score']} |")
    end=('`'+info['end']+'`') if info['end'] is not None else '放弃'
    out += [f"| 终局 | {end} | {record['answer']['score']} |",'',
            f"查看 {info['see']} 次，拒绝 {info['reject']} 次。可回放字段如下。",'',
            '```json',dump(info),'```','',
            '## 统一回原编号后','',
            f"起点 {mark(b,origin)}，本次入口 {mark(b,before)}，出口 {mark(b,edge)}。",
            f"分区 {zone or '无'}，归类 {w.group(b,zone)}。分区和试算不向后传递。",'',
            'X、Y 指唯一支持的分组。XY 容许两者，- 与两者都冲突，Ø 为空。','']
    return '\n'.join(out)


def index(a,history):
    rows=sorted(history.values(),key=lambda t:t['info']['seq'])
    out=[f'# {SHIFT[a]} · 逐次访问','',
         f'已封存 {len(rows)}/{w.SIZE[a]} 次。每页有实际题面、有效试算、终局和端点换算。','',
         '[实验首页](../README.md) · [事前方案](../PLAN.md) · [起点](../origins.json)','',
         'F 免费，P 收费。X、Y 表示起点方向。W、E、N、Z 交叉切换计分与清空。L 重新装回起点。','',
         '| 序 | 访问 | 任务 | 分配型号 | 入口 | 出口 | 分区 | 得分 |',
         '|---:|---|---|---|---|---|---|---:|']
    for rec in rows:
        c,i=rec['case'],rec['info']
        k,b,g=c['id'],c['seed'],c['gen']
        old=w.decode(b,g,c['view']['input'])
        zone,edge=w.answers(c,rec['answer'])
        require(w.stage(g)==a,'wrong shift')
        out.append(f"| {i['seq']} | [{k}]({k}.md) | {title(c['task'])} | {c['model']} | "
                   f"{mark(b,old)} | {mark(b,edge)} | {w.group(b,zone)} | {rec['answer']['score']} |")
    return '\n'.join(out)+'\n'


def incoming(a,stores=None):
    return w.initial() if a==1 else w.advance(w.waves(a)[0],replay(a-1,stores=stores))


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
