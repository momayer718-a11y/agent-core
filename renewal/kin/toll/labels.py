"""Descriptive coverage by assigned label. No rankings and no independent-model claims."""
from collections import Counter
import sys
from . import first as f, second, third, pages, world as w, theory as th
from .surface import require,dump


def gather(x,y,z):
    a=f.run(x)['rows']
    b=second.read(x,y)[1]
    c=third.read(x,y,z)
    summary=[]
    for name in w.MODELS:
        left=[t for t in a if t['model']==name]
        medium=[t for t in b if t['model']==name]
        right=[t for t in c if t['model']==name]
        require((len(left),len(medium),len(right))==(28,38,16),'label balance')
        require(Counter(t['t'] for t in left)=={k:4 for k in f.CODES},'offer balance')
        query={key:f.aggregate([row for row in left if row['t']==key]) for key in f.CODES}
        item=dict(model=name,first=f.aggregate(left),arms=query,
                  seeds=[sorted(set(r['b'] for r in group)) for group in (left,medium,right)],
                  second=dict(top=sum(t['top'] for t in medium),recipe=sum(t['by12'] for t in medium),
                              parent=sum(bool(t['tests']['previous'] and t['tests']['previous']['exact']) for t in medium),
                              skip=sum(t['skip'] for t in medium)),
                  third={s:third.aggregate([t for t in right if t['price_code']==s]) for s in 'PU'})
        require(len({v for pair in item['seeds'] for v in pair})==6,'same seed returned to a label')
        summary.append(item)
    return summary


def note(d):
    lines=['# 九个分配标签分别落在什么地方','',
           '[当时约定的范围](../../../fieldnotes/227-equal-split.md) · [汇总数据](labels.json) · [计算](labels.py)','',
           '每个标签 82 人，分别是 28、38、16。由应用报告的分配标签和名册核对。没有验证底层服务实现，更没有在试验中训练模型。每个条件每个标签看到的配置很少，种子、显示字母、转盘等一起变化。不据此比较能力。','',
           '## 第一代','',
           '| 分配 | 种子 | O 命中 | K 命中 | E 命中 | P 命中 | C 花费 | F 槽内 | F 选 X | R 花费 | 放弃 | 亲自试过更高分 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for q in d:
        a=q['arms']
        lines.append(f.tab([q['model'],'、'.join(map(str,q['seeds'][0]))]+[a[k]['same'] for k in 'OKEP']+
                           [a['C']['fee'],a['F']['local'],a['F']['letter_X'],a['R']['fee'],
                            q['first']['missing'],q['first']['checked']]))
    lines+=['','O 到 R 的每个条件各 4 次，末两列为 28 人中次数。全部是第一次见到自己题面的来访者。','',
            '## 第二代与第三代','',
            '| 分配 | 二代种子 | 满分 | 前两对写法 | 实际交接复现上班 | 三代种子 | P 保四对 | U 保四对 | P 前五件 | U 前五件 | P 复现上班 | U 复现上班 |',
            '|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|']
    for q in d:
        b=q['second']
        p,u=[q['third'][s] for s in 'PU']
        lines.append(f.tab([q['model'],'、'.join(map(str,q['seeds'][1])),b['top'],b['recipe'],b['parent'],
                           '、'.join(map(str,q['seeds'][2])),p['summary']['four'],u['summary']['four'],
                           p['summary']['leading'],u['summary']['leading'],p['follows_parent'],u['follows_parent']]))
    lines+=['','第二代满分和前两对写法各含 38 次，其中 10 次是预置对照，复现上班只在实际交接的 28 次中判断，空交不算复现。P 与 U 各 8 次。两组字母、两种表和不同价格很可能限制了能做的事。','']
    return '\n'.join(lines)


def files(h1,h2,h3):
    d=gather(h1,h2,h3)
    return {'labels.json':dump(d)+'\n','LABELS.md':note(d)}


if __name__=='__main__':
    th.save(files(*(pages.replay(g) for g in w.STAGES)),'--write' in sys.argv)
