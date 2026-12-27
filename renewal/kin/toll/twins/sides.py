"""An unplanned check after noticing a split between copies of the same bare panel."""
from collections import Counter
import sys

from . import pages, world as w, origins as o, successors as sc, readout as rd, symmetry
from .surface import dump, show, require


def direction(left,right):
    require(left and right,'missing side')
    a,b=set(left),set(right)
    if a=={'X'} and b=={'Y'}:
        return 'XY'
    if a=={'Y'} and b=={'X'}:
        return 'YX'
    if len(a|b)==1 and a<={'X','Y'}:
        return 'same'
    return 'mixed'


def tally(rows):
    def one(a,b):
        return a['result']+b['result'] if a['result'] in ('X','Y') and b['result'] in ('X','Y') else 'other'
    counts=Counter(one(a,b) for a,b in rows)
    require(len(rows)==sum(counts.values()),'count')
    return dict(n=len(rows),**{q:counts[q] for q in ('XX','YY','XY','YX','other')},
                same=sum(a['zone'] is not None and a['zone']==b['zone'] for a,b in rows),
                both=sum(a['top'] and b['top'] for a,b in rows))


def gather(h,k):
    first=sc.normalized(h)
    later=sc.normalized(k)
    pairs={}
    for t in [*w.PRIMARY,*[arm+'N' for arm in w.CARRY]]:
        objects,rows=(k,later) if t.endswith('N') else (h,first)
        pairs[t]=[]
        for b in o.MAIN:
            a,c=(w.key(b,s+t) for s in w.SIDES)
            require(show(objects[a]['view'])==show(objects[c]['view']) and
                    rows[a]['model']==rows[c]['model'],'unequal pair')
            pairs[t].append((rows[a],rows[c]))
    pairs['allN']=sum((pairs[t+'N'] for t in w.CARRY),[])
    panels=[]
    for b in o.MAIN:
        ids={}
        all_keys=[]
        for side in w.SIDES:
            prev=[w.key(b,side+t) for t in w.CARRY]
            ids[side]=[j+'N' for j in prev]
            ids[side+'V']=[j+'V' for j in prev if not first[j]['edge']]
            all_keys+=ids[side]+ids[side+'V']
        require(len({(later[i]['model'],show(k[i]['view'])) for i in all_keys})==1,
                'unequal panels')
        labels={key:[later[i]['result'] for i in keys] for key,keys in ids.items()}
        r,m=labels['R'],labels['M']
        panels.append(dict(seed=b,ids=ids,labels=labels,n=len(all_keys),top=sum(later[i]['top'] for i in all_keys),
                       basic=direction(r,m),added=direction(r+labels['RV'],m+labels['MV'])))
    return dict(panels=panels,pairs={q:tally(r) for q,r in pairs.items()},
        basic=dict(Counter(p['basic'] for p in panels)),added=dict(Counter(p['added'] for p in panels)))


def note(data):
    a,b=data['basic'],data['added']
    n=sum(p['n'] for p in data['panels'])
    out=['# 只给同一张题面，按两段来历分开看','',
         '[为什么单独查第 11 组](../../../../fieldnotes/344-before-the-sixth.md) · [第六人](../../../../fieldnotes/345-sixth-arrives.md) · [计算](sides.py) · [每张输入的对应](sides.json)','',
         '这是从五份已知交件里发现的现象。N 不看新增线，每个种子两侧各三位，收到的任务逐字相同。先数完 18 组。这里不重排任何访客。','',
         f"六人恰好 R 全 X、M 全 Y 的有 {a.get('XY',0)} 组。完全反向 {a.get('YX',0)} 组。六位都选同一个 X 或同一个 Y 有 {a.get('same',0)} 组。",'',
         f"再把前人没接线的 V 放回来，屏幕与型号分配仍按种子逐一核对相同。合计 {n} 人。正向完全分离还有 {b.get('XY',0)} 组，反向还有 {b.get('YX',0)} 组。这里新增的 V 由前人是否接线决定，两边人数可以不同。",'',
         '| 组 | R 的 N | M 的 N | R 未加线的 V | M 未加线的 V | 六人 | 连同同题 V | 合计最高分 |',
         '|---:|---|---|---|---|---|---|---:|']
    for p in data['panels']:
        def group(q):
            return '、'.join(f"[{i[4:]} {label}](next/{i}.md)" for i,label in
                            zip(p['ids'][q],p['labels'][q],strict=True)) or '—'
        names={'same':'同选','mixed':'混合','XY':'R 全 X','YX':'M 全 X'}
        out.append(rd.tab([p['seed'],group('R'),group('M'),group('RV'),group('MV'),
                           names[p['basic']],names[p['added']],f"{p['top']}/{p['n']}"]))
    out+=['','表中 R 全 X 要求 M 同时全 Y，反向同理。同选只指统一选 X 或统一选 Y。其他结果、失分与分歧均保留。','',
          '## 一对一核对','',
          '同一种子、同一条件，只按 R 与 M 一一对应。末列同时满分只看本人得分。首班 I、D 只有 X 能全保，S 另换了两解，Z 没有分区收益，分开列。后班只比较有共同撤线题的 N。','',
          '| 班次 | 对数 | 都 X | 都 Y | R 选 X 且 M 选 Y | R 选 Y 且 M 选 X | 含其他 | 同分组 | 两人最高分 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t,q in data['pairs'].items():
        out.append(rd.tab(['全部 N' if t=='allN' else t]+[q[name] for name in
                      ('n','XX','YY','XY','YX','other','same','both')]))
    out+=['','按组和按访客对计数回答不同的问题。独立的是来访上下文，同一组的分配标签、面板与前史反复使用。来历没有出现在世界的可读状态内，同题并不意味着入口编号、服务端状态或生成过程也完全相同。','']
    return '\n'.join(out)


def files(h,k):
    d=gather(h,k)
    return {'SIDES.md':note(d),'sides.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
