"""Track three specified coordinates, comparing the natural formula and its subtrees."""
import sys
from . import book, world, traces, quadratic
from .surface import require

MARKS = (32,40,57)


def readings(row, original):
    harvest = set(row['answer']['picks'])
    fruit = set(row['view']['fruit'])
    def flag(i):
        return { (True, True):'采到', (True, False):'漏采',
                 (False, True):'空采', (False, False):'空置' }[i in fruit,i in harvest]
    def classify(action, target):
        expr = action.get('expr')
        if set(action['picks'])==target:
            return '整图'
        if traces.components(expr,target)['active']:
            return '片段'
        return '无'
    bits = [classify(row['answer'],t) for t in (set(MARKS),original)]
    tried = [int(any(classify(x,t)!='无' for x in row['tests'])) for t in (set(MARKS),original)]
    return [flag(i) for i in MARKS]+bits+tried


def sheet(h, last=4):
    require(last in range(1,5),'bad step')
    list(quadratic.compare(h))
    original=set(h['32-F0']['answer']['picks'])
    rows = ['# 一条二次曲线的三个位置，追到第 '+str(last)+' 位继任者','',
            '[起点与反事实](../../fieldnotes/049-parabola.md) · [实现](../points.py) · [有效片段的定义](../EXTRAS.md)','',
            '位置编号为 10y+x。采到是有果也选，漏采是有果未选，空采是无果却选，空置是无果未选。单独选中三个位置可能只是因为动作面积很大。','',
            '“三点”检查仅选中 32、40、57 的三格图。“全图”检查首代完整的 48 格。“三点”和“全图”两列分别判断终局是完整同形、有作用的等价子式、两者皆无。末两列为有效试算中过任一种的指示值。只在本盘一致不等于重新推出同一多项式。','',
            '| 访问 | 32 | 40 | 57 | 三点 | 全图 | 试过三点 | 试过全图 |',
            '|---|---|---|---|---|---|---:|---:|']
    keys=['32-F0']+[world.key(31,g,a) for a in world.ARMS for g in range(1,last+1)]
    for k in keys:
        v = readings(h[k],original)
        rows.append(f'| [{k}](../live/32/{k[3:]}.md) | '+' | '.join(map(str,v))+' |')
    rows+=['','## 按原样重写的最终式','',
           '这里逐字列出上述访问的最终程序，便于核实哪些位置是被更大的范围顺带选中的。','']
    for k in keys:
        rows.append(f"- {k} · `{h[k]['info']['end'] or '放弃'}`")
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    print(sheet(book.replay(strict=False),int(sys.argv[1]) if sys.argv[1:] else 4),end='')
