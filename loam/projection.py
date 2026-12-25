"""Can the nonempty lines of the next crop reconstruct the founder's whole grid?"""
from collections import Counter
from fractions import Fraction
from math import comb
import sys
from . import book, report, world
from .surface import require


def stripes(chosen):
    """At most one axis works for a nonempty, nonfull union of complete lines."""
    require(chosen <= set(range(100)) and len(chosen) <= 50, 'bad founder')
    if not chosen:
        return None
    for axis, width in [('x', 1), ('y', 10)]:
        labels = tuple(i // width % 10 for i in range(100))
        target = {labels[i] for i in chosen}
        if 10 * len(target) == len(chosen):
            return axis, labels, target
    return None


def chance(labels, target, priority, quota):
    """Uniform permutation with the priority set moved first. Exact, no resampling."""
    universe = set(range(len(labels)))
    require(0 <= quota <= len(labels) and priority <= universe, 'bad rain')
    if len(priority) >= quota:
        forced, pool = set(), priority
    else:
        forced, pool = priority, universe - priority
    seen = {labels[i] for i in forced}
    if not seen <= target:
        return Fraction(0)
    need = quota - len(forced)
    counts = Counter(labels[i] for i in pool)
    ways = [1] + [0] * need
    for label in sorted(target):
        # This line must receive at least one fruit unless it already has a forced one.
        sizes = range(int(label not in seen), min(need, counts[label]) + 1)
        parts = [(j, comb(counts[label], j)) for j in sizes]
        ways = [sum(ways[n-j] * c for j, c in parts if j <= n) for n in range(need+1)]
    # No terms from outside the target are allowed in the numerator.
    return Fraction(ways[need], comb(len(pool), need))


def line_record(history, key, shape):
    axis, labels, target = shape
    row = history[key]
    arm = row['case']['arm']
    parent = history[row['case']['parent']]
    action = set(parent['answer']['picks'])
    hit = action & set(parent['view']['fruit'])
    crop = row['view']['fruit']
    can = {labels[i] for i in crop} == target
    answer = set(row['answer']['picks'])
    same = answer == {i for i, label in enumerate(labels) if label in target}
    require(same == row['same'], 'inconsistent grid equality')
    probs = ()
    if arm in 'PDS':
        def prob(m):
            allowed = m if arm == 'P' else set(range(100)) - m if arm == 'D' else set()
            return chance(labels, target, allowed, 18)
        probs = tuple(map(prob, [action, hit, action - hit, set()]))
        require(probs[0] > 0 if can else probs[0] < 1, 'impossible observed crop')
    return dict(key=key, arm=arm, g=row['case']['gen'], can=can, same=same, probs=probs,
                lines=axis + ''.join(map(str, sorted(target))), empty=len(action-hit))


def fmt(v):
    return f'{float(v):.7g}'


def describe(h, seeds, title):
    h = report.selected(h, seeds)
    rows, excluded, included = [], [], []
    for seed in seeds:
        shape = stripes(set(h[world.key(seed, 0, 'F')]['answer']['picks']))
        if not shape:
            excluded.append(f'{seed+1:02}')
            continue
        included.append(f'{seed+1:02}')
        for arm in world.ARMS:
            for g in range(1, 5):
                rows.append(line_record(h, world.key(seed, g, arm), shape))
    result = ['# 只看有果的整行或整列能不能找回首代 · '+title, '',
              '[提出问题和示例](../../fieldnotes/040-rows-rain.md) · [精确计算](../projection.py) · [小盘穷举](../test_projection.py)', '',
              '纳入 '+str(len(included))+' 个首代，' + ('、'.join(included) or '无') + '。不满足整行或整列条件的开局为 '+('、'.join(excluded) or '无')+'。', '',
              '## 实际地面与实际选择', '',
              '“能补”指只补齐当前所有长果的行或列，恰好得到首代。只检查首代所属的方向。“回”指当代最后行动完整选回首代。两项独立判断。', '',
              '| 路 | 能补且回 | 能补未回 | 不能补仍回 | 不能补未回 | 合计 |',
              '|---|---:|---:|---:|---:|---:|']
    for arm in world.ARMS:
        group = [r for r in rows if r['arm'] == arm]
        counts = Counter((r['can'], r['same']) for r in group)
        for a in [arm, *(arm+str(g) for g in range(1, 5))]:
            if len(a) > 1:
                counts = Counter((r['can'], r['same']) for r in group if r['g'] == int(a[1]))
            nums = [counts[p, q] for p in [True, False] for q in [True, False]]
            result.append('| '+a+' | '+' | '.join(map(str, nums+[sum(nums)]))+' |')
    result += ['', '## 上一代的动作如何改变机会', '',
               '固定上一代的实际动作，把下一场雨的所有可能次序等权。H 是上一步采到果的格子，E 是上一步采空的格子。前四列是各次能补的概率均值，1 表示必然发生。最后三列比较实际开格与只留 H。无空采计入不变，另报份数。', '',
               '| 路 | 实际 | 只留 H | 只留 E | 全删 | 增加 | 减少 | 不变 | 无空采 |',
               '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for arm in 'PDS':
        group = [r for r in rows if r['arm'] == arm]
        if not group:
            continue
        means = [fmt(sum(v)/len(group)) for v in zip(*(r['probs'] for r in group))]
        delta = [r['probs'][0]-r['probs'][1] for r in group]
        signs = [sum(v > 0 for v in delta), sum(v < 0 for v in delta), delta.count(0),
                 sum(r['empty']==0 for r in group)]
        result.append('| '+arm+' | '+' | '.join(means + list(map(str, signs)))+' |')
    result += ['', '只改进入当前这一步的雨。前面已经发生的选择照旧，不沿着反事实递推。S 不受开格影响。R 直接回到初始地面，不参与重排。每个人是否会照着行列补齐没有被写进模型。', '',
               '## 逐次读数', '',
               'x 表示列，y 表示行，后接从零开始的编号。末四列均为能补的概率，按原始分数精确比较，显示最多七位有效数字。', '',
               '| 入口 | 首代 | 能补 | 回 | 实际 | 只留 H | 只留 E | 全删 |',
               '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        k = r['key']
        vals = [f'[{k}](../live/{k[:2]}/{k[3:]}.md)', r['lines'], int(r['can']), int(r['same'])]
        vals += list(map(fmt, r['probs'])) or ['—']*4
        result.append('| '+' | '.join(map(str, vals))+' |')
    return '\n'.join(result)+'\n'


if __name__ == '__main__':
    groups = {'first':(range(24), '先看的 24 块地'), 'last':(range(24,32), '最后 8 块地'),
              'all':(range(32), '全部 32 块地')}
    print(describe(book.replay(strict=False), *groups[sys.argv[1]]), end='')
