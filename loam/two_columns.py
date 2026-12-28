"""Counterfactuals for two different, overlapping parts of the 31st founder."""
from . import book,check,world,traces
from .surface import require


def results(h):
    previous=h['31-F0']
    current=h['31-P1']
    parent=previous['info']['end']
    successor=current['info']['end']
    columns=set(check.exact('x%5==4'))
    scattered=set(check.exact('y==(7*x+12)%23'))
    require(scattered=={15,32,69,86} and scattered&columns=={69},'different reference')
    for row in [previous,current]:
        require(traces.components(row['info']['end'],columns)['active'],'ineffective columns')
    require(not traces.components(successor,scattered)['active'],'full scattered subcondition')
    for expr in (parent, parent.split(' or y==(')[0], parent.replace('x%5==4','0')):
        score=check.independent(expr,previous['view'])
        view=world.view(current['case'],score['picks'])
        require(check.rebuild(current['case'],score['picks'])==view,'different weather')
        known=set(view['fruit'])
        result=check.independent(successor,view)
        yield score['score'],len(columns&known),sorted(scattered&known),result['score']
    for row in [previous,current]:
        keep=check.independent(row['info']['end'].replace('x%5==4','0'),row['view'])
        yield len(row['answer']['picks'])-len(keep['picks']), row['answer']['n']-keep['n']


def describe(h):
    rows = ['# 两列和四点后来怎样了','',
            '[起点和第一次干预](../../fieldnotes/050-two-columns.md) · [有效子式规则](../EXTRAS.md) · [程序](../two_columns.py)','',
            '列表示第 4、9 两列。点表示 15、32、69、86。二者在 69 重叠。每组分开数当前有几处结果、最终开格覆盖几处、整图或有效子式是否出现。','',
            '“原文”只表示起作用的那个条件逐字重现。“等价”是有效条件开格位置相同，拼法不同。“整图”表示整个提交恰好只选该条件覆盖的区域。“无”允许别的部分组合覆盖局部。','',
            '| 位置 | 列中果 | 选列中 | 两列条件 | 四点中果 | 选四点中 | 四点条件 | 终局与首代 41 格全同 |',
            '|---|---:|---:|---|---:|---:|---|---|']
    for key in ['31-F0']+[world.key(30,g,a) for a in world.ARMS for g in range(1,5)]:
        r=h[key]
        x=set(r['answer']['picks'])
        f=set(r['view']['fruit'])
        cells=[f'[{key}](../live/31/{key[3:]}.md)']
        for expr in ['x%5==4','y==(7*x+12)%23']:
            target=set(check.exact(expr))
            flags=traces.components(r['info']['end'],target)
            exact=any(p['piece']==expr and p['active'] for p in flags['matched'])
            tag='整图' if x==target else '原文' if exact else '等价' if flags['active'] else '无'
            cells.extend([str(len(f&target)),str(len(x&target)),tag])
        cells.append('首代' if key.endswith('0') else '是' if r['same'] else '否')
        rows.append('| '+' | '.join(cells)+' |')
    rows.extend(['','注重作用而非字面的小片段只检查明列的语法子树。未通过此判据不排除更复杂的等价改写。'])
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    import sys
    h=book.replay(strict=False)
    if sys.argv[1:]==['--trace']:
        print(describe(h),end='')
    else:
        print(*results(h),sep='\n')
