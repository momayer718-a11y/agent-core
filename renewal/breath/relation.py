"""Exact signed differences and exact pair matching are separate observables."""
from . import metrics as m, pages, verify
from .surface import require


def delta(pair,region):
    a,b = pair
    return (frozenset((a-b)&region),frozenset((b-a)&region))


def compare(output,base,region):
    old,new = delta(base,region),delta(output,region)
    where = m.same_places(output,base,region)
    if not any(old):
        key = 'indistinct'
    elif old==new:
        key = 'direct'
    elif old[::-1]==new:
        key = 'reverse'
    else:
        key = 'neither'
    if key in ('direct','reverse'):
        require(where['lost']==where['new']==0 and
                where['same' if key=='direct' else 'reverse']==where['original'],'relation')
    pair = m.exact(output,base,region)
    if pair in ('direct','reverse'):
        require(pair==key,'inconsistent orientation')
    return dict(relation=key,pair=pair,**where)


def survey(r):
    for b in range(1,9):
        initial = tuple(map(m.mask,m.early(r,b,1)))
        for label,tags in m.PAIRS.items():
            if all((b,5,t) in r for t in tags):
                final = tuple(m.mask(r[b,5,t]) for t in tags)
                for base,point in [('first',initial),('founders',m.FOUNDERS)]:
                    for name,region in m.SHAPES.items():
                        yield dict(block=b,condition=label,reference=base,zone=name,
                                   **compare(final,point,region))


def table(h):
    rows = list(survey(verify.audit(h)))
    require(len(rows)==192,'expected comparisons')
    lines = ['# 在同一个位置，是否还是同一边多开了它','',
             '看到[第 5 块调换组](../../fieldnotes/121-relation.md)后增加的检查。'
             '先将两个二值开关逐格相减，再要求整个区域的差图一致。'
             '“同”表示所有原位置方向一致且没多出新差异，“反”表示所有位置恰好反向，“·”表示都没有。'
             '“双图”还要求双方各自的开关也精确匹配。没有起始分歧时按不可辨认处理。','',
             '顺序均为表中左侧在前。00 / 00r 没有祖先，顺序由事前方案指定，用来估计巧合。'
             '一位来访者可对应多条同盘路线。下列每行均为八块地的重复对照，行与行不独立。','']
    codes = {'direct':'同','reverse':'反','neither':'·','indistinct':'无'}
    for target,name in [('first','首次扩大时实际来访者'),('founders','最初的两段程序')]:
        for zone,area in [('rim','外圈 40 格'),('full','全盘 140 格')]:
            lines += [f'## {name} · {area}','',
                      '| 路线 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 差图同 / 反 | 双图同 / 反 |',
                      '|---|---|---|---|---|---|---|---|---|---|---|']
            for condition,tags in m.PAIRS.items():
                group = [z for z in rows if z['zone']==zone and z['condition']==condition and
                         z['reference']==target]
                counts = [' / '.join(str(sum(z[key]==v for z in group)) for v in ('direct','reverse'))
                          for key in ('relation','pair')]
                cells = [' / '.join(tags)]+[codes[z['relation']] for z in group]+counts
                lines.append('| '+' | '.join(cells)+' |')
            lines.append('')
    return '\n'.join(lines)


if __name__=='__main__':
    print(table(pages.replay()),end='')
