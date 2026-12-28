"""Rebuild every displayed offer and accepted action. Never publish private gate data."""
import json
from . import world as w, surface, graphs as g
from .surface import dump,require

LIVE = w.HERE/'live'
TASK = {'N':'排线','D':'租用','E':'租用换位','U':'等价补线','V':'等价补线换位',
        'P':'奖励共同邻居','M':'惩罚共同邻居'}


def note(c):
    b,r,t,a = (c[k] for k in ('block','seed','task','arm'))
    p = w.exposure(b,r)
    if t=='N':
        return '整张关系图。'+('保留原关系。' if a=='A' else '按逐点邻居数尽量重接。')
    if t in 'DE':
        k = w.key(b,r,'N',a)
        return (f'插口只来自 [{k}]({k}.md) 的匿名终局。原图在 {w.offered(b,r,t,"A")} 批，'
                f'重接图在 {w.offered(b,r,t,"B")} 批。线路的来源在 {w.offered(b,r,t,a)} 批。')
    names = p['names']['wire']
    x,y = (' '.join(g.display(p[k],names)) for k in ('hidden','foil'))
    return ('保留其余关系。' if a=='A' else '只在断口四点之外改接，允许改变四点的外邻。')+f'目标为 {x}，另一接法为 {y}。'


def page(record):
    c = record['case']
    info = record['info']
    t = c['task']
    arm = '原关系' if c['arm']=='A' else '重接'
    out = [f"# {c['id']} · {TASK[t]} · {arm}",'',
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


def index(history):
    rows = sorted(history.values(),key=lambda t:t['info']['seq'])
    out = ['# 换掉载体以后的逐次行动','',
           f'已封存 {len(rows)}/{w.MAX} 次独立访问。每个链接包含来访者实际看到的任务、全部有效试算和终局。','',
           '[事前方案](../PLAN.md) · [原图取材](../../../fieldnotes/138-seams.md)','',
           '编号依次是旧地块、种子、任务与组别。A 保留原关系，B 保持逐点邻居数后重接。D、E 接收 N 的匿名终局。U、V、P、M 另起，均未见被剪掉的两条线。','',
           '| 序 | 访问 | 任务 | 分配型号 | 终局 | 得分 |','|---:|---|---|---|---|---:|']
    for record in rows:
        c = record['case']
        k = c['id']
        i = record['info']
        last = i['end'] or '放弃'
        out.append(f"| {i['seq']} | [{k}]({k}.md) | {TASK[c['task']]} | {c['model']} | `{last}` | {record['answer']['score']} |")
    return '\n'.join(out)+'\n'


def replay(base=LIVE, strict=True):
    history = {}
    for g in w.STAGES:
        cases = w.rebuild(g, history)
        for c in cases:
            k = c['id']
            path = base/(k+'.md')
            if not path.exists():
                continue
            raw = path.read_text()
            data = json.loads(raw.split('```json\n')[-1].split('\n```')[0])
            record = w.derive(c, data)
            require(page(record) == raw, 'different public page '+k)
            history[k] = record
        if any(c['id'] not in history for c in cases):
            require(not strict, 'partial study')
            break
        require(max(t['info']['seq'] for t in history.values()) == len(history), 'out of order')
    require(sorted(t['info']['seq'] for t in history.values()) == list(range(1,len(history)+1))
            and {p.stem for p in base.glob('*.md')} == set(history)|{'README'}, 'unexpected pages')
    if history:
        require((base/'README.md').read_text() == index(history), 'public index mismatch')
    return history


if __name__ == '__main__':
    h = replay()
    print('verified', len(h), 'visits and', sum(len(t['tests']) for t in h.values()),'trials')
