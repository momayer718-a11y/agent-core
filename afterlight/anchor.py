"""Observer-only. Exhaust the endpoint questions, without selecting a history."""
from collections import Counter
from itertools import combinations
from . import recognition
from .surface import require,dump


def questions():
    options=recognition.observed()['valid']
    labels=sorted(set(''.join(options[0]['old'])))
    require(len(options)==4 and len(labels)==4,'different history')
    rows=[]
    for e in range(1,7):
        for v in labels:
            groups=[]
            for answer in (False,True):
                ids=[i for i,r in enumerate(options,1) if (v in r['old'][e-1])==answer]
                positions={name:sorted({options[i-1]['homes'][name] for i in ids})
                           for name in ('01248','01289')}
                groups.append(dict(answer=answer,ids=ids,positions=positions))
            require(sorted(i for g in groups for i in g['ids'])==[1,2,3,4],'not a partition')
            fixed=[name for name in ('01248','01289')
                   if all(len(g['positions'][name])==1 for g in groups if g['ids'])]
            rows.append(dict(e=e,v=v,groups=groups,fixed=fixed,
                             trace=''.join('1' if v in r['old'][e-1] else '0' for r in options)))
    pairs=[]
    for i,j in combinations(range(len(rows)),2):
        signatures=set(zip(rows[i]['trace'],rows[j]['trace'],strict=True))
        if len(signatures)==4:
            pairs.append([i+1,j+1])
    counts=Counter(','.join(r['fixed']) or 'neither' for r in rows)
    return dict(questions=rows,counts=dict(counts),distinguishing_pairs=pairs,
                pair_trials=len(rows)*(len(rows)-1)//2)


def render():
    q=questions()
    lines=['# 一次提问，找回哪个名字','',
       '[先写下的问题](../fieldnotes/470-a-question-to-the-lost-world.md) · [四种对应的原表](RECOGNITION.md) · '
       '[计算](anchor.py) · [每种回答及全部能区分的配对](anchor.json)','',
       '只做观察者的反事实。跨世界对应并未作为历史事实保存，没有人能在本实验里实际回答以下问题。'
       '从四种完整保留干预的列对应出发，各自计算若它为真，知道这套对应的人会怎样回答。'
       '只问“新条件 e 对应的旧线碰过旧端点 v 吗？”只要回答后剩下的每一种合法译法都同意该名字的匿名行，'
       '就说这条回答认出了这个名字。要求每个可能回答都能做到。','',
       '## 两个都能排除一半解释的问题','',
       '[20 号的 258](second/06-20-K.md)属于第 122 行。旧世界真正用过的新增解是 01248。'
       '四种译法按原表排序，条件 3 分别指向 34、37、49、79。','',
       '| 问题 | 回答是 | 回答否 |','|---|---|---|',
       '| 这条线碰到过 3 吗 | 34 或 37。01248 还可能是 122 或 123 | 49 或 79。01248 仍有两种可能 |',
       '| 这条线碰到过 4 吗 | 34 或 49。01248 必为 122 | 37 或 79。01248 必为 123 |','',
       '第一问认出了另一个名字 01289。第二问才分得出 258 对应的是旧世界中用过的解，还是和它同分的另一个。'
       '都只剩两种翻译，但留下的两种分歧不同。这里没有给四种读法赋概率。','',
       '## 全部结果','',
       f"24 个问题，{q['counts'].get('01248',0)} 个能定出 01248，{q['counts'].get('01289',0)} 个能定出 01289，"
       f"{q['counts'].get('neither',0)} 个两个都无法确定。下面的序号从 1 开始。每格先列剩余译法编号，再列 01248 和 01289 各自还能对应的行。"
       '横杠是一个不可能得到的回答。','',
       '| 序号 | 条件 | 端点 | 回答否 | 回答是 | 能定出的名字 |',
       '|---:|---:|---:|---|---|---|']
    def cell(g):
        if not g['ids']:
            return '—'
        parts=[g['ids'],g['positions']['01248'],g['positions']['01289']]
        return ' / '.join('、'.join(map(str,t)) for t in parts)
    for i,row in enumerate(q['questions'],1):
        a,b=map(cell,row['groups'])
        lines.append(f"| {i} | {row['e']} | {row['v']} | {a} | {b} | {'、'.join(row['fixed']) or '无'} |")
    lines+=['',f"不限制问法，一个是非题至多给出两种回答，分不开四种对应。"
        f"取两个不同问题，{q['pair_trials']} 对中有 {len(q['distinguishing_pairs'])} 对能区分全部四种。"
        '例如同时问条件 3 碰过 3 和碰过 4 吗。仍无法区分其他响应完全相同的行，更不能凭此建立一条曾经送达的历史。','',
        '只有新世界本身时，即便把七种干预作用在所有落点，四种译法也会给出逐项相同的读数。'
        '任何只根据这些读数选下一次干预的方法，在四种译法下都能走出完全一样的记录。'
        '要打破这种对称，至少得带来一条由表外事实担保、方向相关的消息。若事后指定一种翻译，它只是一条命名规则。']
    return {'ANCHOR.md':'\n'.join(lines)+'\n','anchor.json':dump(q)+'\n'}
