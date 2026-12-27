"""Which actual actor would two lists seem to identify? No extra visit is generated."""
from collections import Counter,defaultdict
from functools import lru_cache
import sys
from . import world as w, pages, first as f, theory as th, readout as ro
from .surface import require,dump

SOURCES=('K','C')
KEYS=[w.key(b,t+a) for b in w.SEEDS for t in SOURCES for a in 'AB']


@lru_cache(None)
def emissions():
    options=defaultdict(list)
    for mark in th.all_matchings():
        for z in th.candidates(mark):
            options[z].append(frozenset(th.candidates(mark)))
    require(set(options)==set(th.CELLS) and all(len(s)==225 for s in options.values()),'bad projection')
    return options


def hypothetical(z,common):
    if z is None:
        return None
    histogram=Counter(len(c.intersection(common)) for c in emissions()[z])
    require(sum(histogram.values())==225 and (histogram[0]==0 if z in common else True),'impossible total')
    if len(common)==1:
        require(histogram[0]==(0 if z in common else 216),'one alternative')
    return dict(lost=histogram[0],histogram=[histogram[i] for i in range(7)])


def find(k,h1,h2):
    b=int(k[:2])
    x=w.decode(k,h1[k])
    y=w.decode(k,h2[k])
    l=w.layout(b)
    a=w.outcome(b,h1[k])
    n=w.outcome(b,h2[k])
    even=th.kept(a,y)==4 if y else False
    local=f.describe(k,h1[k])['local']
    require(a==ro.parse(b,2,h2[k]['view'])[0],'not actual first contacts')
    common=tuple(sorted(set(th.candidates(a))&set(th.candidates(n))))
    precise=tuple(q for q in common if w.trace(q,l['rotors'][1])==a and w.trace(q,l['rotors'][2])==n)
    if even:
        require(y in common,'middle actor was possible')
    unique=len(common)==1
    candidate=common[0] if unique else None
    if local and x==y and y is not None:
        require(y in precise,'actually fixed arrangement lost')
    if not local:
        category='unrelated' if x else 'empty'
    elif not unique:
        category='multiple' if common else 'impossible'
    elif x==candidate:
        category='original'
    elif y==candidate:
        category='later'
    else:
        category='other'
    return dict(id=k,b=b,t=k[-2],x=x,y=y,M=a,N=n,local=local,matched=y is not None and x==y,
                has_parent=x is not None,full=even,common=common,precise=precise,unique=unique,
                only=candidate,points_to_y=unique and candidate==y,points_to_x=unique and candidate==x,
                category=category,possible_in_both=bool(precise),present=x in common)


def count(sub):
    return dict(n=len(sub),**{key:sum(r[key] for r in sub)
               for key in ('local','matched','full','unique','points_to_x','points_to_y','possible_in_both','present')},
               no_origin=sum(not r['local'] and r['unique'] for r in sub),
               unique_local=sum(r['local'] and r['unique'] for r in sub),
               known_later=sum(r['category']=='later' and r['possible_in_both'] for r in sub),
               histogram=dict(Counter(len(r['common']) for r in sub)),
               categories=dict(Counter(r['category'] for r in sub)))


def together(h1,h2):
    rows=[find(k,h1,h2) for k in KEYS]
    return dict(rows=rows,groups={tag:count([r for r in rows if tag=='all' or r['t']==tag])
                                   for tag in ('all',*SOURCES)})


def project(d,h3):
    rows=[]
    for q in d['rows']:
        for p in 'PU':
            key=q['id']+p
            r=h3[key]
            z=w.decode(key,r)
            require(ro.parse(q['b'],3,r['view'])[0]==q['N'],'changed second transfer')
            common=q['common']
            what=hypothetical(z,common)
            rows.append(dict(id=key,t=q['t'],b=q['b'],p=p,category=q['category'],local=q['local'],
                             exact=q['unique'] and z==q['only'],chose_common=z in common,
                             has_common=bool(common),unique=q['unique'],at_y=z==q['y'] and z is not None,
                             at_x=z==q['x'] and z is not None,z=z,counterfactual=what))
    return rows


def word(z):
    return ''.join(map(str,z)) if z else '—'


def note(d):
    lines=['# 哪位才是那两张清单的共同作者','',
           '[在第二代进入前提出的问题](../../../fieldnotes/219-wrong-author.md) · [代码](authorship.py) · [72 条实际路线](authors.json) · [模型选择](SECOND.md)','',
           '固定第一代 K 和 C 的 72 份交件。第一张 M 由第一班动作和机器生成，第二张 N 按第二班分组和另一套转盘生成。先统一工件编号，暂时不读任何一代的动作，列出能同时解释两张清单的五五分。再回头读取原始交件。','',
           '| 路线 | 份数 | 第一班按分组留痕 | 第二班四对全保 | 共同解唯一 | 唯一且等于第一班 | 唯一且等于第二班 | 第一班未靠分组留痕仍唯一 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for tag,v in d['groups'].items():
        lines.append(f.tab([tag]+[v[k] for k in 'n local full unique points_to_x points_to_y no_origin'.split()]))
    allrows=d['rows']
    local=[q for q in allrows if q['local'] and q['unique']]
    wrong=[q for q in local if q['category']=='later']
    fixed=[q for q in wrong if q['possible_in_both']]
    lines+=['',f"第一班确实按分组留痕且交集唯一，共 {len(local)} 条。其中 {len(wrong)} 条唯一解恰好等于后来交出的分组，却不等于第一班实际的分组。再把两次真实转盘顺序告诉观察者，仍有 {len(fixed)} 条允许两次都按那个新分组压出完全相同的痕迹。",'',
            '只要第二班把四对都放好，随后按自己分组取四道接触，那它自己的分组一定同时解释两张表。这个保证来自装置。两张清单能共同支持一个现在的答案，不保证它在第一班也存在。全体压痕完全绕过了第一班的分组，不能用它判断来源。第一班和第二班本就相同时，两个吻合计数会重合。','',
            '## 逐条披露','',
            '工件按最初的 0 到 9 编号，不同于题面上的新名字。每个分组取含 0 的一侧。知道顺序后只问一件事，同一个固定分组能不能在两台槽内装置各留下实际这张表。第一班的全体压痕不使用分组，故另列。','',
            '| 第一班 | 第二班 | 按分组压痕 | 第一班分组 | 第二班分组 | 共同解数 | 唯一解 | 知道顺序后余几解 | 判读 |',
            '|---|---|---|---|---|---:|---|---:|---|']
    tags=dict(unrelated='全体压痕',empty='第一班空交',multiple='多解',impossible='不相容',original='原先就在',
              later='后来才有',other='另有解释')
    for q in allrows:
        keys=[q['id']]
        lines.append(f.tab([ro.pages_for(keys,1),ro.pages_for(keys,2),'是' if q['local'] else '否',word(q['x']),
                            word(q['y']),len(q['common']),word(q['only']),len(q['precise']) if q['local'] else '—',
                            tags[q['category']]]))
    lines+=['','读数以实际交件为准。后台枚举用到的跨代身份对应只在观察端保留，来访者没有收到它。','']
    return '\n'.join(lines)


def later(rows):
    lines=['# 把两张清单合起来的唯一解释，下一代会再选它吗','',
           '[第一、二代原始动作的对照](AUTHORS.md) · [第三代实际选择](THIRD.md) · [全部 144 条](projection.json)','',
           '第三代只看第二张表。P 要为每一对争一分，U 每对没有收益。这里先读真正提交的分组，后面的表才有模拟。','',
           '| 组别 | 两表唯一解 | 第三代吻合唯一解 | 其中后来才有的解 | 第三代吻合这个后来解 | 第一班全体压痕仍唯一 | 第三代又选它 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    parts=[]
    for code in ('P','U','KP','KU','CP','CU'):
        subset=[r for r in rows if r['p']==code[-1] and (len(code)==1 or code[0]==r['t'])]
        parts.append((code,subset))
        unique=[r for r in subset if r['unique']]
        later=[r for r in unique if r['category']=='later']
        global_marks=[r for r in unique if r['category']=='unrelated']
        lines.append(f.tab([code,len(unique),sum(r['exact'] for r in unique),len(later),sum(r['exact'] for r in later),
                     len(global_marks),sum(r['exact'] for r in global_marks)]))
    lines+=['','后来才有要求第一班确实按分组留痕，两张表唯一能同时支持的五五分只在第二班出现。第三班若也选择它，延续的是一个中途长出来的答案。','',
            '## 假如再留一张表','',
            '这里没有第四位来访者。取第三代实际交件，假设按该分组换新均匀转盘留四道槽内接触。每份有效交件各有 225 张可能的表。不使用第一、二代工装顺序。只对原本已有共同解的路线问，追加的表会不会让三张再无共同解。','',
            '| 组别 | 有效且原来有共同解 | 交件在原交集内 | 唯一解却选了别的 | 让三张无解的表数 / 全部假想表 |',
            '|---|---:|---:|---:|---:|']
    for k,sub in parts:
        q=[r for r in sub if r['has_common'] and r['counterfactual'] is not None]
        x=sum(r['counterfactual']['lost'] for r in q)
        lines.append(f.tab([k,len(q),sum(r['chose_common'] for r in q),sum(r['unique'] and not r['exact'] for r in q),
                            ro.pct(x,len(q)*225)]))
    lines+=['','若前两张的共同解只有一个，第三代恰好选择它，225 张都保住它。若选任何一个别的分组，只有 9 张意外相容，216 张会抹去共同解释。在这一层数学推演中，换掉唯一解带来的不相容率恰好是 96%。这项比率来自装置全部可能输出，不能当成实测的第四代结果。','']
    return '\n'.join(lines)


def files(h1,h2,h3=None):
    d=together(h1,h2)
    if h3 is None:
        return {'authors.json':dump(d)+'\n','AUTHORS.md':note(d)}
    rows=project(d,h3)
    return {'projection.json':dump(rows)+'\n','PROJECTION.md':later(rows)}


if __name__=='__main__':
    n=3 if '--project' in sys.argv else 2
    th.save(files(*(pages.replay(g) for g in range(1,n+1))),'--write' in sys.argv)
