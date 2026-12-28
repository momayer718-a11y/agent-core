"""Rebuild every displayed offer and accepted action. Never publish private gate data."""
import json
from . import world as w, surface
from .surface import dump,require

LIVE = w.HERE/'live'
TASK = {'F':'不限货口','C':'每口一种'}


def note(c):
    return {'A':'保留第一种前后对应。','B':'保留第二种前后对应。','X':'打乱对应，与 Y 面板相同。',
            'Y':'打乱对应，与 X 面板相同。'}[c['arm']]


def page(record):
    c = record['case']
    info = record['info']
    t = c['task']
    arm = '真实对应' if c['arm'] in 'AB' else '共同打乱'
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
    out = ['# 只传前后关系的逐次配货','',
           f'已封存 {len(rows)}/{w.MAX} 次独立访问。每个链接包含来访者实际看到的任务、全部有效试算和终局。','',
           '[事前方案](../PLAN.md) · [原图取材](../../../../fieldnotes/157-opaque.md)','',
           '编号依次为组号、F 不限或 C 每口一种、A 或 B 保留原有前后对应和 X 或 Y 共同打乱。第 1–5 组为发现例的重排，第 6–10 组为追加检验。','',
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
