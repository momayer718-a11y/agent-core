"""Rebuild every displayed offer and accepted action. Never publish private gate data."""
import json
from . import world as w, surface
from .surface import dump,require

def live(g):
    return w.HERE/w.NAMES[g]


STAGE={1:'装槽',2:'上架',3:'分室'}
LEVEL={'O':'无现成单','K':'已给高分单','E':'同酬','P':'原分法有利','C':'槽内收费',
       'F':'工艺同酬','R':'全体收费'}
CAL={'ZA':'原关系槽压','ZB':'移植槽压','ZH':'现成单槽压','ZX':'无关压痕','ZY':'同表重访'}


def title(g,t):
    if g==1:
        return LEVEL[t[0]]+('，原关系' if t[1]=='A' else '，移植')
    if g==2:
        return CAL.get(t,'实际接触，'+t)
    return ('同室加分' if t[-1]=='P' else '同室不加分')+'，'+t[:2]


def note(c):
    g,b,t=(c[k] for k in ('gen','seed','task'))
    if g==1:
        goal=w.displayed(b,1,w.target(b,t[1]))
        return f'事前对应分组的一边为 {goal}，未向当事人标出。'
    if g==2 and t in CAL:
        return '预置接触对照，另由一位新人解题。'
    parent=w.key(b,t[:2])
    return f'只给出从 [{parent}](../{w.NAMES[g-1]}/{parent}.md) 得到的四对接触，已重新命名。'


def page(record):
    c = record['case']
    info = record['info']
    t = c['task']
    g = c['gen']
    out = [f"# {c['id']} · {STAGE[g]} · {title(g,t)}",'',
           f"封存序号 {info['seq']}。分配型号 `{c['model']}`。"+note(c),'',
           '[全部访问](README.md) · [事前方案](../PLAN.md)','',
           '## 来访者实际可见的任务','', '```text',surface.show(record['view']),'```','',
           '| 步骤 | 提交 | 得分 |','|---|---|---:|']
    for i,test in enumerate(record['tests'],1):
        out.append(f"| 试算 {i} | `{test['expr']}` | {test['score']} |")
    end = ('`'+info['end']+'`') if info['end'] is not None else '放弃'
    out += [f"| 终局 | {end} | {record['answer']['score']} |",'',
            f"查看 {info['see']} 次，拒绝 {info['reject']} 次。可复算的有效动作如下。",'',
            '```json',dump(info),'```','']
    return '\n'.join(out)


def index(g,history):
    rows = sorted(history.values(),key=lambda t:t['info']['seq'])
    out = [f'# 第 {g} 代 · {STAGE[g]}','',
           f'已封存 {len(rows)}/{w.SIZE[g]} 次独立访问。每页有实际题面、全部有效试算及终局。','',
           '[事前方案](../PLAN.md) · [原来的十件](../../pulse/UNBUNDLED.md)','',
           '编号开头是种子号。第一代 A、B 分别为原关系与移植，第二代 Z 开头的是对照，第三代末尾 P、U 为有无奖励。','',
           '| 序 | 访问 | 任务 | 分配型号 | 终局 | 得分 |','|---:|---|---|---|---|---:|']
    for record in rows:
        c = record['case']
        k = c['id']
        i = record['info']
        last = i['end'] or '放弃'
        require(c['gen']==g,'wrong generation')
        out.append(f"| {i['seq']} | [{k}]({k}.md) | {title(g,c['task'])} | {c['model']} | `{last}` | {record['answer']['score']} |")
    return '\n'.join(out)+'\n'


def incoming(g,stores=None):
    return None if g==1 else w.handover(g,replay(g-1,stores=stores))


def replay(g,strict=True,stores=None):
    base=live(g) if stores is None else stores[g]
    history={}
    cases=w.wave(g,incoming(g,stores))
    for c in cases:
        k=c['id']
        path=base/(k+'.md')
        if not path.exists():
            continue
        raw=path.read_text()
        info=json.loads(raw.split('```json\n')[-1].split('\n```')[0])
        rec=w.derive(c,info)
        require(raw==page(rec),'altered record '+k)
        history[k]=rec
    require(not strict or len(history)==w.SIZE[g],'incomplete stage')
    require(sorted(r['info']['seq'] for r in history.values())==list(range(1,len(history)+1))
            and {p.stem for p in base.glob('*.md')}==set(history)|{'README'},'index')
    require((base/'README.md').read_text()==index(g,history),'incorrect public index')
    return history


if __name__=='__main__':
    for gen in w.STAGES:
        print('verified',gen,len(replay(gen)))
