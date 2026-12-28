"""Read-only verification of the empty-site analysis and the two legal forks."""
import argparse
from dataclasses import asdict
import json
from math import comb

from loam.surface import require
from . import review as r, tail, twins, relocate
from .report import link, cells


def ledger(rows, transitions):
    steps = {s.name: s for s in transitions}
    require(len(steps) == len(transitions) == 96, 'need three handoffs per block')
    for p in rows:
        item = asdict(p)
        item['always_empty'] = sorted(tail.guaranteed(p.block-1, p.gen))
        item['diff'] = p.diff
        item['geometry'] = p.geometry
        t = steps.get(p.d.name)
        require((p.gen == 4) == (t is None), 'no unseen successors')
        item['next'] = None
        if t:
            require(t.k == p.d.opened_in+p.d.opened_out and t.fee == p.charge
                    and sum(t.counts.values()) == comb(32, t.k), 'different intervention')
            item['next'] = dict(asdict(t), average=t.average, delta=t.delta)
        yield json.dumps(item, default=str, separators=(',', ':')) + '\n'


def percent(x):
    return f'{float(x)*100:+.2f}'


def counts(values):
    return ' / '.join(map(str, values))


def table(rows, transitions, h):
    out = ['# 没有果子的地方，前人还能影响什么？', '',
           '[空格怎么选](../fieldnotes/085-always-empty.md) · [半盘反例](../fieldnotes/086-halves.md) · '
           '[等量换位](../fieldnotes/087-same-pay.md) · [两对同分算式](../fieldnotes/088-two-actual.md) · '
           '[全部 128 对及 96 次换位分布](tail.jsonl)', '',
           '只复核原五代实验的封存记录。D 按雨序先在上一人没开的地方结果，S 完全按照雨序结果。'
           '在两路上，每场雨最后 32 格均不可能结果。每次固定首代选区 A。'
           '只看这 32 格，先算 A 内的开格率减去 A 外的开格率，再以 D 减 S。'
           '正值表示 D 比 S 更偏向 A。偏向差以百分点表示，按地块等权。', '',
           '## 同一结论在不同分组下是否保持', '',
           '左侧每行在当时取对应组。空采收费会逐代切换，两行计价组的成员并不固定。'
           '几何摘要只看左、右、上、下四个半盘中果子最多的那一半，并列取平均。'
           '只用它描述眼前的果子排列，没有让它代替任何人的行动或生成下一盘。', '',
           '| 统计范围 | 每代地块数 | 第 1 代 | 第 2 代 | 第 3 代 | 第 4 代 |',
           '|---|---:|---:|---:|---:|---:|']
    groups = [('实际开格均值', rows, 3), ('实际开格中位数', rows, 4),
              ('半盘摘要均值', rows, 6), ('首代 50 格', [p for p in rows if p.original == 50], 3),
              ('首代不足 50 格', [p for p in rows if p.original < 50], 3),
              ('当代空采免费', [p for p in rows if not p.charge], 3),
              ('当代空采扣分', [p for p in rows if p.charge], 3),
              ('去掉 09 和 32 号', [p for p in rows if p.block not in (9, 32)], 3)]
    for desc, group, j in groups:
        values = [tail.summary(group, g) for g in tail.TIMES]
        require(all(v[0] == values[0][0] for v in values), 'unbalanced group')
        out.append(cells([desc, values[0][0], *(percent(v[j]) for v in values)]))
    out += ['', '## 每块地的四次偏向差和三次换位', '',
            '前三列的符号按时间排列。0 表示恰好相等。D 单路只看自身偏向，另两列都用 D 减 S。'
            '最后三列的单位是果子数。每次只对 D 在 32 个必空位置里的开格做等量换位。'
            '下一盘实际落在首代范围内的果子数，减去所有等量排法下这个数量的平均值。'
            '逐次只算一跳，绝不把假想地面继续交给后人。', '',
            '| 地块 | D 单路 | 实际配对 | 摘要配对 | 第 1 代 | 第 2 代 | 第 3 代 | 第 4 代 | D1→D2 | D2→D3 | D3→D4 |',
            '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    act = tail.cycles(rows)
    geo = tail.cycles(rows, 'geometry')
    for b in range(1, 33):
        ps = [p for p in rows if p.block == b]
        ts = [t for t in transitions if int(t.name[:2]) == b]
        require([p.gen for p in ps] == [1, 2, 3, 4] and [t.name for t in ts] ==
                [p.d.name for p in ps[:3]], 'wrong order')
        raw = ''.join('+' if p.d.actual > 0 else '-' if p.d.actual < 0 else '0' for p in ps)
        out.append(cells([link(f'{b:02}-F0'), '`'+raw+'`', '`'+act[b]+'`', '`'+geo[b]+'`',
                          *(percent(p.diff) for p in ps), *(f'{float(t.delta):+.3f}' for t in ts)]))
    out += ['', '## 只改当代不可能结果的位置', '',
            '固定打开总数、当下采到的逐颗位置、分数和其余 68 格的全部开关。'
            '位置重排不必对应合法短算式。每块地的排法数是从 32 个格子中选 k 个的组合数，'
            'k 是实际在这 32 格内打开的数量。用两种组合计数算法核对。', '',
            '| 交接 | 有位置可换 | 可改变首代范围内果数 | 实际均值 | 等量换位均值 | 差值 | 更多 / 更少 / 平 |',
            '|---|---:|---:|---:|---:|---:|---|']
    for g in range(1, 4):
        n, active, _, varies, fact, alt, delta, votes = relocate.summary(transitions, g)
        out.append(cells([f'D{g}→D{g+1}', f'{active}/{n}', f'{varies}/{n}',
                          f'{float(fact):.3f}', f'{float(alt):.3f}', f'{float(delta):+.3f}', counts(votes)]))
    out += ['', '## 同一个人亲自试过的同分动作', '',
            '查所有有下一人的实际访问。只留试算与终局采到相同的果子、开格数相同、开关不同的情形。'
            '这一部分允许改变末 32 格以外的空处。没有把试算当成真的提交。'
            '最后一列固定下一位的实际算式，只给它换一张盘重算。', '',
            '| 实际访问 | 已提交的试算号 | 未提交的试算号 | 只在提交里开的格子 | 只在替代里开的格子 | 下一位 | 果子从哪里挪到哪里 | 同一后继算式的采中数 |',
            '|---|---:|---:|---|---|---|---|---|']
    for p in twins.twin_actions(h):
        for k in p.successors:
            before, after, _, _, x, y = twins.effects(h, p, k)
            shift = counts(before)+' → '+counts(after) if before else '不动'
            out.append(cells([link(p.key), p.earlier, p.trial, counts(p.opened_only),
                              counts(p.trial_only), link(k), shift, f'{x} → {y}']))
    out += ['', '## 复核格式', '',
            '在仓库根目录使用 `python3 -B -m renewal.evidence`。JSONL 每行一块地的一个时点。'
            '坐标编号为 10y+x。actual 表示该路偏向，geometric 表示半盘摘要，单位为比例。'
            'halves 的 L、R、T、B 表示左、右、上、下。diff 和 geometry 是两种配对差。'
            'next 为紧接的一次换位，counts 的键为下一盘落在首代范围的果子数，值为排法数。'
            'variable_positions 是随排法会改变有无果子的格数。第四代没有下一人，next 为空。'
            '比例和平均值用精确分数的字符串保存。', '']
    return '\n'.join(out)


def build():
    h, atlas = r.book.replay(), r.atlas_masks()
    r.verify_sources(h, atlas)
    rows = tail.pairs(h, atlas)
    steps = relocate.steps(h)
    return {'tail.jsonl': ''.join(ledger(rows, steps)), 'TAIL.md': table(rows, steps, h)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for fn, data in build().items():
        path = r.HERE / fn
        if args.write:
            path.write_text(data)
        require(data == path.read_text(), 'different evidence file ' + fn)
    print('verified 128 pairs and 96 observed transitions, including the two legal alternatives')


if __name__ == '__main__':
    main()
