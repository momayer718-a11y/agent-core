"""Exact law of fruit transfers under a single fresh random ordering, with coupled S."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from math import comb, prod
import sys
from . import book, world
from .surface import require


def draws(n, good, k):
    den = comb(n, k)
    for i in range(max(0, k-n+good), min(k, good)+1):
        yield i, Fraction(comb(good, i) * comb(n-good, k-i), den)


@lru_cache(None)
def push_back(n, f, m, a, q):
    """Move m places, a of which are in the f targets, to the back before taking q."""
    require(0 <= a <= m <= n and 0 <= f-a <= n-m and 0 <= q <= n-m, 'bad partition')
    out = Counter()
    for k, weight in draws(n, m, q):
        # k of the q old places are displaced. Their relative order and the order of
        # the unmarked places are independent of the marks' locations in the shuffle.
        for lost, left in draws(m, a, k):
            for gained, right in draws(n-m, f-a, k):
                out[gained-lost] += weight * left * right
    require(sum(out.values()) == 1, 'not a probability distribution')
    if n > m:
        require(sum(d*p for d,p in out.items()) == q*(Fraction(f-a,n-m)-Fraction(f,n)),
                'marginal expectation disagrees')
    return tuple(sorted(out.items()))


def transfers(n, target, opened, arm, quota=18):
    universe = set(range(n))
    require(arm in ('P','D') and target <= universe and opened <= universe and
            0 <= quota <= n, 'invalid shift')
    first = opened if arm == 'P' else universe-opened
    if len(first) >= quota:
        back, q, sign = universe-first, quota, 1
    else:
        # In reversed time, the excluded suffix is a sample with the priorities reversed.
        back, q, sign = first, n-quota, -1
    law = push_back(n, len(target), len(back), len(back & target), q)
    return {sign*d:p for d,p in law}


def measure(h, seed, arm, step):
    key = world.key(seed, step, arm)
    r = h[key]
    c = r['case']
    f = set(h[world.key(seed, 0, 'F')]['answer']['picks'])
    x = set(h[c['parent']]['answer']['picks'])
    plain = h[world.key(seed, step, 'S')]
    b, y = set(plain['view']['fruit']), set(r['view']['fruit'])
    added, removed = y-b, b-y
    won, lost = len(added & f), len(removed & f)
    d = won-lost
    dist = transfers(100,f,x,arm)
    require(len(added) == len(removed) and d == r['inside']-plain['inside'] and
            dist.get(d,0) > 0, 'unsupported observation')
    return dict(key=key, wrong=len(x&f if arm=='D' else x-f), moved=len(added), won=won, lost=lost,
                d=d, p=sum((p for i,p in dist.items() if i>0), Fraction(0)),
                mean=sum(i*p for i,p in dist.items()), full=len(y&f)==18, same=r['same'])


def fmt(n):
    return f'{float(n):.6g}'


def report(h, seeds, steps, title):
    result = ['# 当天换了哪些果子，换天气还会不会回来 · '+title, '',
              '[提出问题](../../fieldnotes/042-all-twenty-four.md) · [精确计数](../rebound.py) · [所有小盘次序的核对](../test_rebound.py)', '',
              '每一步都只重排当下这一次的雨，锁住真实的直接前代。参考是同代 S，与干预用同一场雨。先看实际果子转移，再看均匀重新排列的平均结果。每格是当前一代在所列地块中的合计。期望与概率显示六位有效数字，接近整数会舍入。', '',
              '| 路 | 换位 | 区内换入 | 区内换出 | 实际净增 | 均匀雨平均净增 | 实际增加 / 减少 / 平 | 预计增加的份数 | 全在原区 | 最终整图相同 |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for arm in 'PD':
        for g in steps:
            rr = [measure(h,s,arm,g) for s in seeds]
            diff = [r['d'] for r in rr]
            values = [str(sum(r[k] for r in rr)) for k in ('moved','won','lost','d')]
            values += [fmt(sum(r['mean'] for r in rr)),
                       f"{sum(v>0 for v in diff)} / {sum(v<0 for v in diff)} / {diff.count(0)}",
                       fmt(sum(r['p'] for r in rr)), str(sum(r['full'] for r in rr)),
                       str(sum(r['same'] for r in rr))]
            result.append('| '+arm+str(g)+' | '+' | '.join(values)+' |')
    rr = [measure(h,s,'D',2) for s in seeds]
    result += ['', '## 第二次耗竭，从各自的前代重新算起', '',
               '若对每块地独立重排第二场雨，全部净增加的机会为 '+fmt(prod(r['p'] for r in rr))+'。这是固定开格后的天气计算。选这项是因为已经看过前 24 块地，不能充当事前检验，也不能解释成模型行为的发生概率。', '',
               '越界是第一位继任开到首代范围内的格数。为零时，耗竭只压低首代范围外的位置。净增指相对同一天气的 S2，多少颗额外果子落在首代范围。正增概率指这个数严格大于零的机会。', '',
               '| 位置 | 越界 | 换位 | 区内换入 | 区内换出 | 实际净增 | 平均净增 | 正增概率 |',
               '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in rr:
        key = r['key']
        values = [str(r[k]) for k in ('wrong','moved','won','lost','d')] + [fmt(r[k]) for k in ('mean','p')]
        result.append(f'| [{key}](../live/{key[:2]}/D2.md) | '+' | '.join(values)+' |')
    if 4 in steps:
        result += ['', '## 第一位选了完整反面，后面三步发生了什么', '',
                   '每格依次给出 18 颗果子落在首代范围的颗数、与首代开格的相关、是否整图一致。点击可看程序。', '',
                   '| 地块 | D2 | D3 | D4 |', '|---|---|---|---|']
        for s in seeds:
            if not h[world.key(s,1,'D')]['complement']:
                continue
            cells = []
            for g in range(2,5):
                r = h[world.key(s,g,'D')]
                msg = f"{r['inside']} / {r['phi']:+.3f} / " + ('是' if r['same'] else '否')
                cells.append(f'[{msg}](../live/{s+1:02}/D{g}.md)')
            result.append(f'| {s+1:02} | '+' | '.join(cells)+' |')
    result += ['', '## 计算方式', '',
               '以 D 为例。前代选了 m 格，其中有 a 格在首代范围。对照 S 的前 18 颗里，落在这 m 格的有 k 颗。这 k 颗被换掉，补上按次序随后遇到的 k 个未开位置。', '',
               '先用超几何分布算 k。在给定 k 时，被换掉的 k 格是 m 格中的均匀子集，新补上的 k 格是其余格中的均匀子集。两个子集独立。分别计算其中有多少属于首代，用换入减换出，再对 k 求加权平均，得到所有可能净增量的概率。', '',
               'P 优先范围够大时，只要将未选位置视作被压到最后的一组。优先位置不足 18 个时，反向读雨序，先求末 82 格的变化，取相反数。每一步都校验概率和、独立计算的边际期望，以及真实净增量确实在可能取值内。']
    return '\n'.join(result)+'\n'


if __name__ == '__main__':
    groups = dict(second=(range(32),(1,2),'全部 32 块地，前两位'),
                  first=(range(24),(1,2),'先看的 24 块地，前两位'),
                  last=(range(24,32),range(1,5),'最后 8 块地'), all=(range(32),range(1,5),'全部 32 块地'))
    print(report(book.replay(strict=False), *groups[sys.argv[1]]), end='')
