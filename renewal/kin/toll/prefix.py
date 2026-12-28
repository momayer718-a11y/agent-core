"""A visible five-character error can have more than one explanation."""
from collections import Counter
from functools import lru_cache
import sys
from . import world as w, pages, theory as th, first, readout as ro
from .surface import show,require,dump


def templates(contacts,letters):
    text=''.join(contacts)
    require(contacts==sorted(contacts) and all(tuple(sorted(pair))==tuple(pair) for pair in contacts)
            and len(set(text))==8 and len(letters)==10,'order')
    first=text[:4]
    five=text[:5]
    earliest=first+min(set(letters)-set(first))
    lone=first+min(set(letters)-set(text))
    require(earliest in (five,lone) and five!=lone,'third possibility')
    return five,earliest,lone


@lru_cache(None)
def baseline():
    counts=Counter()
    for m in th.all_matchings():
        letters=w.ABC[2]
        contacts=w.print_edges(m,letters)
        five,early,lone=templates(contacts,letters)
        def held(z):
            return sum((p[0] in z)==(p[1] in z) for p in contacts)
        require(held(five)==3 and held(lone)==4 and held(early) in (3,4),'unexpected result')
        counts['same' if five==early else 'different']+=1
    require(sum(counts.values())==4725,'missing example')
    return dict(counts)


def describe(k,r):
    v=r['view']
    five,early,lone=templates(v['contacts'],v['letters'])
    expr=r['info']['end']
    submitted=r['answer']['picks'][0] if expr else ''
    sides=(set(five),set(v['letters'])-set(five))
    literal=expr==five
    same=set(submitted) in sides
    attempted=any(q['expr']==five for q in r['tests'])
    if same:
        require(r['answer']['parts']==[3],'one pair must split')
    return dict(key=k,order=r['info']['seq'],label=r['case']['model'],card=' '.join(v['contacts']),
                view=show(v),points=v['points'],answer=expr,price=r['answer']['score'],
                paid=bool(expr and v['points'] and r['answer']['score']<24),skip=not expr,
                pattern=five,unused=early,unpaired=lone,literal=literal,equivalent=same,
                tried=attempted,only_tried=attempted and not literal,diverge=five!=early,
                prefix_alone=literal and five!=early,ambiguous=literal and five==early,
                literal_free=expr==lone,first_unoccupied=expr==early,
                solved=set(submitted) in (set(lone),set(v['letters'])-set(lone)))


def aggregate(rows):
    fields='paid skip literal equivalent tried only_tried diverge prefix_alone ambiguous literal_free first_unoccupied solved'.split()
    copies=[r for r in rows if r['literal']]
    cards=Counter(r['card'] for r in copies)
    return dict(n=len(rows),**{k:sum(q[k] for q in rows) for k in fields},cards=len(cards),
                repeated=sum(k>1 for k in cards.values()),labels=dict(Counter(r['label'] for r in copies)),
                all_labels=dict(Counter(r['label'] for r in rows)),
                unlike_early_when_diverged=sum(q['diverge'] and q['literal_free'] for q in rows),
                failed_by_missing_single=sum(q['paid'] and q['literal'] for q in rows))


def slices(rows,g):
    if g==2:
        out=[('前 118 次',rows[:118])]
        for cut in (118,121):
            old={r['view'] for r in rows[:cut]}
            later=rows[cut:]
            out.append((f'第 {cut+1} 次起',later))
            out.append((f'第 {cut+1} 次起的新题',[r for r in later if r['view'] not in old]))
        out.append(('第二代全部',rows))
        return out
    return [('第三代 P',[q for q in rows if q['points']]),('第三代 U',[q for q in rows if not q['points']])]


def gather(h,g):
    rows=sorted((describe(k,r) for k,r in h.items()),key=lambda q:q['order'])
    require(len(rows)==w.SIZE[g] and all(h[r['key']]['case']['gen']==g for r in rows),'wrong phase')
    totals={tag:aggregate(v) for tag,v in slices(rows,g)}
    return dict(stage=g,counts=totals,rows=rows,baseline=baseline())


def note(d):
    g=d['stage']
    b=d['baseline']
    lines=['# 错在第五个字符，能否在别的面板上再出现','',
           '[何时发现这类动作](../../../fieldnotes/244-same-mistake.md) · [为何要两个截点](../../../fieldnotes/245-one-separates.md) · [逐份记录](prefix'+str(g)+'.json) · [程序](prefix.py)','',
           '只检查实际公开的提交，不读想法。前两对直接连写占四个字符。第五个字符有三种自然的补法。按清单继续抄一位，取整个字母表里之前没用过的第一位，或取清单外两个落单工件中较早的那位。','',
           f"第一种必拆开第三对，只能保住三对。第三种保住四对。第二种必定与其中一个相同。枚举所有 4,725 张清单，第二种与第一种在 {b['same']:,} 张上逐字相同，其余 {b['different']:,} 张与第三种相同。这是字典序和组装规则造成的。",'',
           '| 口径 | 总数 | 失分交件 | 逐字前五 | 同分组含互补 | 试过前五但没原样提交 | 逐字前五涉及清单种数 | 涉及分配标签数 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for title,r in d['counts'].items():
        lines.append(first.tab([title,r['n'],r['paid'],r['literal'],r['equivalent'],r['only_tried'],r['cards'],len(r['labels'])]))
    lines+=['','逐字前五取提交本身与清单连写前五个字符完全一致。若只看分组一致，补集、顺序和大小写均不影响对应。失分只含有效且未拿到最高分的交件。第三代 U 两个工件同室得零分，交前五个也不导致失分。','',
            '## 把相同和不同的预测拆开','',
            '| 口径 | 两种预测不同的题数 | 此时照清单取第五位 | 此时取最早未用字母 | 两种预测相同且交了前五位 |',
            '|---|---:|---:|---:|---:|']
    for title,r in d['counts'].items():
        lines.append(first.tab([title,r['diverge'],r['prefix_alone'],r['unlike_early_when_diverged'],r['ambiguous']]))
    lines+=['','列出本批所有出现过逐字前五、试过它、或仅与它分组相同的交件。最后一列问的是若改用最早未用工件，还能不能得到同样的五个字符。','',
            '| 访问 | 序 | 分配 | 题面清单 | 提交 | 得分 | 逐字 | 试算过 | 同组 | 两种预测相同 |',
            '|---|---:|---|---|---|---:|---|---|---|---|']
    selected=[r for r in d['rows'] if r['tried'] or r['equivalent']]
    for r in selected:
        yn=lambda x:'是' if x else '否'
        lines.append(first.tab([ro.pages_for([r['key']],g),r['order'],r['label'],r['card'],r['answer'] or '空交',
                         r['price'],yn(r['literal']),yn(r['tried']),yn(r['equivalent']),yn(not r['diverge'])]))
    if not selected:
        lines.append(first.tab(['无']+['—']*9))
    if g==2:
        lines+=['','前 118 次用于发现，119 次起用来复查。问题落入公开版本时已封存 121 次，另报严格时间截面。新题指题面全文没有在对应截止点以前出现过，按访问计数，后段同一张新题仍可能多次进入。两种分段相互重叠，不合并计数。']
    lines+=['','没有把一个人的错误写进另一个人的题面。重复的可能是形成这种答案的条件。一致的交件不证明来访者都使用同一种内部方法。','']
    return '\n'.join(lines)


def files(h,g):
    d=gather(h,g)
    return {f'prefix{g}.json':dump(d)+'\n',f'PREFIX{g}.md':note(d)}


if __name__=='__main__':
    stage=int(sys.argv[1])
    th.save(files(pages.replay(stage),stage),'--write' in sys.argv)
