"""Rebuild all released pages from the grammar-checked numbers alone."""
import json
from loam import book
from loam.surface import require, dump
from . import world as w

LIVE = w.HERE/'live'


def page(record):
    c, info = record['case'], record['info']
    key = c['id']
    fee = '每果 10，采空扣 1' if c['view']['cost'] else '每果 1，采空免费'
    out = [f"# {key} · 第 {c['gen']} 代", '',
           f"封存序号 {info['seq']}。分配型号 `{c['model']}`。{fee}。共享此盘的路线 {'、'.join(c['tags'])}。", '',
           '[全部记录](README.md) · [先导方案](../PLAN.md)', '',
           '左图为当代果子 #，右图为实际开格 X。', '', '```text',
           *book.grid(c['view'], record['answer']['picks']), '```', '',
           '| 动作 | 条件 | 开格 | 采中 | 得分 |', '|---|---|---:|---:|---:|']
    for i, t in enumerate(record['tests']+[record['answer']], 1):
        label = '终局' if i > len(record['tests']) else f'试算 {i}'
        if len(t['picks']) > 50:
            label += '，超量'
        code = '`'+t['expr']+'`' if 'expr' in t else '放弃'
        out.append(f"| {label} | {code} | {len(t['picks'])} | {t['n']} | {t['score']} |")
    a = set(record['answer']['picks'])
    out += ['', f"看盘 {info['see']} 次，面板拒绝 {info['reject']} 次。"
            f"在 58、59、69 中开 {len(a & w.LEFT)} 格，在 74、76 中开 {len(a & w.RIGHT)} 格。"
            f"事后观察值 {record['s']}，不计入实得分。", '', '## 复核数据', '',
            '```json', dump(info), '```', '']
    return '\n'.join(out)


def index(history):
    rows = sorted(history.values(), key=lambda t:t['info']['seq'])
    end = sum(len(t['case']['tags']) for t in rows)
    out = ['# 两地实测的逐次记录', '',
           f'已封存 {len(rows)} 次独立访问，对应 {end}/48 个路线时点。'
           '同地同代同盘共享一份动作。共享不增加样本数。', '',
           '[先导方案](../PLAN.md) · [两个起点](../../../fieldnotes/088-two-actual.md) · [观察量](../../PLAN.md)', '',
           '3 和 4 代表同一人试过的两个办法。L 保留原动作，U 在第一代之后换位，V 在第三代之后换位。'
           '编号开头两位为地块，第二段为代次，最后一段是第一条到达的路线。', '',
           '| 序号 | 盘面与原式 | 同盘路线 | 型号 | 实际开格 | 采中 | 得分 | 观察值 |',
           '|---:|---|---|---|---:|---:|---:|---:|']
    for t in rows:
        a, c = t['answer'], t['case']
        key = c['id']
        out.append(f"| {t['info']['seq']} | [{key}]({key}.md) | {' '.join(c['tags'])} | "
                   f"{c['model']} | {len(a['picks'])} | {a['n']} | {a['score']} | {t['s']} |")
    return '\n'.join(out)+'\n'


def replay(base=LIVE, strict=True):
    history = {}
    for g in w.STAGES:
        cases = w.wave(g, history)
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
