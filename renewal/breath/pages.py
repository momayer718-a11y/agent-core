"""Public visit pages and observational extrapolations. Never written to a gate."""
import json
from . import world as w, check, surface
from .surface import dump, require

LIVE = w.HERE/'live'


def extrapolate(record):
    code = record['info']['end']
    if code is None:
        return '放弃', None
    try:
        selected = surface.select(code,14)
    except (ArithmeticError, ValueError, RecursionError):
        return '无定义', None
    require(list(check.picks(code,14))==selected,'extension disagreement')
    if record['view']['height']==10:
        require([i for i in selected if i<100]==record['answer']['picks'], 'restriction drift')
    return ('超量' if len(selected)>70 else '可用'), frozenset(selected)


def readout(record):
    kind, shape = extrapolate(record)
    if shape is None:
        return kind
    return f"{kind}，T {len(shape&w.T)}，C {len(shape&w.C)}，差 {w.score(shape):+d}"


def grid(record):
    y = set(record['answer']['picks'])
    v = record['view']
    for j in range(v['height']):
        idx = range(10*j,10*j+10)
        yield f'{j:2} '+''.join('#' if i in v['fruit'] else '.' for i in idx)+'    '+''.join(
            'X' if i in y else '.' for i in idx)


def page(record):
    c, info = record['case'], record['info']
    key = c['id']
    height = c['view']['height']
    out = [f"# {key} · 第 {c['gen']} 代 · {height} 行", '',
           f"封存序号 {info['seq']}。分配型号 `{c['model']}`。路线 {'、'.join(c['tags'])}。"
           f"每颗 1 分，空采不扣分，最多开 {5*height} 格。", '',
           '[全部记录](README.md) · [事前方案](../PLAN.md)', '',
           '左边 # 为当代果子，右边 X 为实开。', '', '```text', *grid(record), '```', '',
           '| 动作 | 实际程序 | 格数 | 采中 | 得分 |', '|---|---|---:|---:|---:|']
    for i,t in enumerate(record['tests']+[record['answer']],1):
        label = '终局' if i>len(record['tests']) else f'试算 {i}'
        if len(t['picks'])>height*5:
            label += '，超量'
        expr = '`'+t['expr']+'`' if 'expr' in t else '放弃'
        out.append(f"| {label} | {expr} | {len(t['picks'])} | {t['n']} | {t['score']} |")
    mode = '现场十四行' if height==14 else '另在十四行离线求值，不参加交接'
    out += ['', f"看盘 {info['see']} 次，面板拒绝 {info['reject']} 次。{mode}。{readout(record)}。"
            'T 为 12、13 行，C 为 10、11 行。', '', '## 复查所需的数值记录', '',
            '```json', dump(info), '```', '']
    return '\n'.join(out)


def index(history):
    rows = sorted(history.values(),key=lambda t:t['info']['seq'])
    count = sum(len(t['case']['tags']) for t in rows)
    out = ['# 世界伸缩的逐次记录','',
           f'已封存 {len(rows)} 次独立访问，覆盖 {count}/{w.MAX} 个逻辑位置。'
           '同盘合并只计一次，00 和 00r 独立作答。', '',
           '[事前方案](../PLAN.md) · [最初的两段程序](../../../fieldnotes/105-breath.md)', '',
           '第一代 14 行，第二至四代 10 行，第五代回到 14 行。末代首字母为内圈来源，次字母为旧外圈来源。'
           '0 表示清空，S 表示新四行全部没有果子。中间三代的十四行读数仅为离线求值。', '',
           '| 序号 | 查看盘面和原式 | 路线 | 型号 | 开格 | 采中 | 终局式在十四行的读数 |',
           '|---:|---|---|---|---:|---:|---|']
    for t in rows:
        a,c = t['answer'],t['case']
        k = c['id']
        out.append(f"| {t['info']['seq']} | [{k}]({k}.md) | {' '.join(c['tags'])} | "
                   f"{c['model']} | {len(a['picks'])} | {a['n']} | {readout(t)} |")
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
