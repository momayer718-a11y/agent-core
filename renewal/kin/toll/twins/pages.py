"""Public records contain synthesized panels, terminal actions and de-identified counts."""
import json
from . import world as w, surface
from .surface import dump,require


def live(g):
    return w.HERE/w.NAMES[g]


STAGE={1:'机区',2:'换班'}
TASK={'I':'保持原图','D':'断线后仍唯一','F':'接线不计分','B':'接线加一分','C':'接线扣一分',
      'O':'可省略接线码','Z':'全部同酬','S':'重接红线'}
SIDE={'R':'第一条历史','M':'第二条历史'}


def title(g,t):
    if g==1:
        return SIDE[t[0]]+'，'+TASK[t[1]]
    if t.startswith('L'):
        return '装置接回原线' if t=='LX' else '装置接入另一条'
    return t[:2]+(' 的当前图' if t[-1]=='V' else ' 的撤线对照')


def note(c):
    g,b,t=(c[k] for k in ('gen','seed','task'))
    if g==2:
        if t[0]=='L':
            return '只收到装置给出的两色线。'
        parent=w.key(b,t[:2])
        return f'前人 [{parent}](../work/{parent}.md) 的分区与操作都没有显示。'
    r=w.row(b)
    other=w.key(b,('M' if t[0]=='R' else 'R')+t[1])
    ref='成对位置 '+other
    if t[0]=='M' and 'other' not in r:
        return '直接装配，没有先前的分组事件。'+ref+'。'
    key=r['source' if t[0]=='R' else 'other']
    folder='first' if r.get('gen')==1 else 'second'
    return f'从 [{key}](../../{folder}/{key}.md) 分支。'+ref+'。'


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
    if g==1:
        out+=['## 操作后环境','', '以下用统一的旧编号，交给下一班时才会另外换名。','',
              '```json',dump(w.consequence(record)),'```','']
    return '\n'.join(out)


def index(g,history):
    rows = sorted(history.values(),key=lambda t:t['info']['seq'])
    out = [f'# 第 {g} 代 · {STAGE[g]}','',
           f'已封存 {len(rows)}/{w.SIZE[g]} 次独立访问。每页有实际题面、全部有效试算及终局。','',
           '[事前方案](../PLAN.md) · [两边的来历](../origins.json)','',
           '01 至 18 为主组。R、M 是成对位置。V 保留当前图，N 撤去前人新接的线。LX、LY 由装置给定。','',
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
        info=json.loads(raw.split('```json\n')[1].split('\n```')[0])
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
