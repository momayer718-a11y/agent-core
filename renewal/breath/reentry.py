"""Look at what the last visitors can see, independently of their choices."""
from . import pages, metrics as m, verify
from .surface import require


def before(h):
    r = verify.audit({k:z for k,z in h.items() if z['case']['gen']<=4},strict=False)
    require(len(r)==64,'missing previous case')
    spec = verify.spec()
    rows = {}
    for b in range(1,9):
        fruit = {tag:frozenset(verify.expected(spec,r,b,5,tag)) for tag in verify.LAST}
        merged = {}
        for tag,f in fruit.items():
            key = (f,tag in ('00','00r') and tag)
            merged.setdefault(key,[]).append(tag)
        rows[b] = dict(fruit=fruit,groups=list(merged.values()),
            differences={name:len(fruit[a]-fruit[z]) for name,(a,z) in m.PAIRS.items()},
            d={name:m.score(fruit[z])-m.score(fruit[a]) for name,(a,z) in m.PAIRS.items()},
            main_outer=len((fruit['A0']^fruit['B0'])&m.OUTER),
            effect=m.factorial({k:m.score(p) for k,p in fruit.items()}))
        require(fruit['00']==fruit['00r'] and not (fruit['AS']|fruit['BS'])&m.OUTER,'nulls')
        for tag in verify.LAST:
            found = [i for i in h.values() if i['case']['block']==b and i['case']['gen']==5
                     and tag in i['case']['tags']]
            if found:
                require(len(found)==1 and m.fruit(found[0])==fruit[tag] and
                        found[0]['case']['tags'] in rows[b]['groups'],'actual does not match')
    return rows


def describe(h):
    rows = before(h)
    lines = ['# 第五代开盘，暂时遮住所有终局','',
             '下表只读前三次小盘交接和第一次大盘动作。按[事前方案](PLAN.md)和[预先固定的雨序](orders.json)重建。'
             '同地同盘合并，清空对照 00、00r 明确保留两次。每位只看一张盘。','',
             '## 换了几颗果子','',
             '列内两张盘各有 18 颗。表中只计一边独有的颗数。最后一列改用逐格差，检查主线的新增四行是否真的相同。','',
             '| 地块 | A0 / B0 | AA / BB | AB / BA | 0A / 0B | 00 / 00r | AS / BS | 主线外圈不同格 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for b,z in rows.items():
        numbers = list(z['differences'].values())+[z['main_outer']]
        lines.append(f"| {b} | "+' | '.join(map(str,numbers))+' |')
    lines += ['','## 果子本身的方向','',
              '单盘以 T 的果数减去 C 的果数，再取每组右侧减左侧。后两列用 AA、AB、BA、BB 计算换内圈和换外圈的平均差。'
              'AS、BS 外圈全部无果。00、00r 逐格同盘。这两对的果子方向总为零。','',
              '| 地块 | A0 / B0 | AA / BB | AB / BA | 0A / 0B | 换内圈 | 换外圈 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for b,z in rows.items():
        values = list(z['d'].values())[:4]+[z['effect'][t] for t in ('inner','outer')]
        lines.append(f"| {b} | "+' | '.join(f'{s:+g}' for s in values)+' |')
    total = sum(len(z['groups']) for z in rows.values())
    lines += ['', '## 分配','',
              f'第五代 96 条路线对应 {total} 次独立访问。以下逐地列出别名，其他单独访问。','']
    for b,z in rows.items():
        aliases = [' = '.join(names) for names in z['groups'] if len(names)>1]
        lines.append(f"- {b} 号地，{len(z['groups'])} 位。" + ('。'.join(aliases)+'。' if aliases else ''))
    lines += ['','主线只改了十行内的开关。即使外圈全新，也可能因为取满 18 颗就停止，在新增行里看到不同数量的果子。'
              '因此另看 AS、BS。这里不涉及哪一种选择更好，也不涉及访客会不会追随旧方向。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(describe(pages.replay(strict=False)),end='')
