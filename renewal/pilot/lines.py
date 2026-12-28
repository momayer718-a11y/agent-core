"""A post-hoc readout of the current fruit alone. Does not touch any active visit."""
from loam import book
from loam.surface import require
from canopy import book as follow
from . import pages


def lines(f):
    rows = {i//10 for i in f}
    cols = {i%10 for i in f}
    if len(rows) == 5 and len(cols) > 5:
        return '行', sorted(rows), [i for i in range(100) if i//10 in rows]
    if len(cols) == 5 and len(rows) > 5:
        return '列', sorted(cols), [i for i in range(100) if i%10 in cols]
    return None


def classify(data):
    records = []
    for k,r in sorted(data.items()):
        result = lines(r['view']['fruit'])
        if not result:
            continue
        axis, coord, y = result
        out = r['answer']
        actual = out['picks']
        f = set(r['view']['fruit'])
        require(len(y) == 50 and f <= set(y), 'bad geometry')
        records.append(dict(id=k, axis=axis, which=coord, fee=r['view']['cost'], exact=actual==y,
                            gap=len(set(y)^set(actual)), size=len(actual), harvest=out['n'],
                            score=out['score'], expr=r['info']['end']))
    return records


def counts(data, records, fee):
    return (sum(v['view']['cost']==fee for v in data.values()),
            sum(x['fee']==fee for x in records),
            sum(x['fee']==fee and x['exact'] for x in records))


def collections():
    return [('loam',book.replay()),('canopy',follow.replay()),('pilot',pages.replay())]


def report(groups):
    out = ['# 仅凭当前有果行列的事后检查', '',
           '[读法固定时的记录](../../fieldnotes/100-only-lines.md) · [代码](lines.py)', '',
           '恰有五行有果且有果的列超过五列时，预测选择五整行。若恰有五列有果且行数超过五，'
           '预测选择五整列。其他情形不预测。只和实际非空终局全盘逐格比较。', '',
           '| 数据 | 空采计价 | 所有访问 | 可预测 | 全盘相同 | 其他选择 |',
           '|---|---|---:|---:|---:|---:|']
    detail = []
    labels = dict(loam='五代', canopy='六路干预', pilot='两地先导')
    for group, data in groups:
        records = classify(data)
        for fee in (0,1):
            total, n, same = counts(data, records, fee)
            out.append(f"| {labels[group]} | {'扣分' if fee else '免费'} | {total} | {n} | {same} | {n-same} |")
        for t in records:
            k = t['id']
            url = f'live/{k}.md' if group=='pilot' else f'../../{group}/live/{k[:2]}/{k[3:]}.md'
            seq = '、'.join(map(str,t['which']))
            charge = '扣分' if t['fee'] else '免费'
            expr = '`'+t['expr']+'`' if t['expr'] else '放弃'
            detail.append(f"| [{k}]({url}) | {charge} | {t['axis']} {seq} | {t['size']} | "
                          f"{t['harvest']} | {t['gap']} | {expr} |")
    out += ['', '能预测的盘里，只有相差 0 格才算全盘相同。未给出预测的盘不算失败也不算成功。'
            '两地先导属于提出这条读法的资料。此前 688 份也不是盲留出。相邻访问共享历史，'
            '不能把这些频率当成计价的随机干预效应。', '',
            '| 记录 | 计价 | 果子在何处 | 终局开格 | 采中 | 相差格数 | 实际终局 |',
            '|---|---|---|---:|---:|---:|---|', *detail, '']
    return '\n'.join(out)


if __name__ == '__main__':
    from pathlib import Path
    text = report(collections())
    require(text==Path(__file__).with_name('LINES.md').read_text(), 'line summary drift')
    print('verified all current-view row/column predictions')
