"""Question in note 307, method added after reading some successor returns.

Compare each visitor-built single-solution panel with the installed panel
for that seed and solution. No visit is repeated for the analysis.
"""
import sys

from . import origins as o, world as w, readout as rd, pages, symmetry, successors as sc
from .surface import require, dump, show


def compare(k, v, installed, seed, target, added):
    ref=w.row(seed)
    control=ref['missing' if target=='X' else 'false']
    z=ref['old' if target=='X' else 'novel']
    ids=[v['id'],installed['id']]
    require(v['model']==installed['model']==w.model(seed,2),'different model')
    views=[k[j]['view'] for j in ids]
    graphs=[rd.original_names(seed,2,screen) for screen in views]
    base=w.damage(seed,'R','F')
    require(graphs==[w.splice(base,e) for e in (added,control)],'wrong link')
    identical=added==control
    require(identical==(views[0]==views[1])==(show(views[0])==show(views[1])),'different screen')
    scores=[[rd.keep(graph,cut) for cut in o.CUTS] for graph in graphs]
    require(all([x for x,n in zip(o.CUTS,values,strict=True) if n==max(values)]==[z]
                and max(values)==8 for values in scores),'different winners')
    differences=sum(a!=b for a,b in zip(*scores,strict=True))
    require(identical==(differences==0),'wrong payoff comparison')
    return dict(seed=seed,target=target,actual=added,control=control,identical=identical,
                changed=differences,v=ids[0],device=ids[1],v_choice=v['result'],device_choice=installed['result'],
                v_raw=v['raw'],device_raw=installed['raw'],v_top=v['top'],device_top=installed['top'],
                partition=bool(v['zone']) and v['zone']==installed['zone'],
                literal=bool(v['raw']) and v['raw']==installed['raw'])


def summarize(rows):
    devices={r['device'] for r in rows}
    return dict(visits=len(rows),seeds=len({r['seed'] for r in rows}),devices=len(devices),
                v_top=sum(q['v_top'] for q in rows),
                device_top=len({q['device'] for q in rows if q['device_top']}),
                partition=sum(q['partition'] for q in rows),literal=sum(q['literal'] for q in rows),
                unanimous=sum(all(q['partition'] for q in rows if q['device']==d) for d in devices),
                differences=sorted({r['changed'] for r in rows}))


def gather(h,k):
    require(len(k)==w.SIZE[2] and len(h)==w.SIZE[1],'incomplete')
    first=sc.normalized(h)
    later=sc.normalized(k)
    rows=[]
    for seed in o.MAIN:
        for side in w.SIDES:
            for arm in w.CARRY:
                i=w.key(seed,side+arm)
                a=first[i]
                target=a['effect']
                if target not in ('X','Y'):
                    continue
                j=w.key(seed,'L'+target)
                rows.append(compare(k,later[i+'V'],later[j],seed,target,a['edge']))
    require(len({r['v'] for r in rows})==len(rows),'duplicate V')
    return dict(rows=rows,groups={key:summarize([r for r in rows if flag is None or r['identical']==flag])
                for key,flag in [('same',True),('alternate',False),('all',None)]})


def note(d):
    out=['# 同一份唯一最优解，谁接的线可以换吗','',
         '[第 307 条的提问](../../../../fieldnotes/307-wire-counterfactual.md) · [第 352 条的比较范围](../../../../fieldnotes/352-before-anyone-chose.md) · [计算](paired_links.py) · [逐次比较](paired-links.json)','',
         '这是换班中途添加的比较。只取新增线让 X 或 Y 成为唯一全保分组的实际交接。为每位留线者 V 找同一种子、同一分配标签、同一唯一最优分组的装置题。LX 是装置恢复原线，LY 是装置接上一条只支持 Y 的线。无人工补答。','',
         '| 实际线与装置线 | V 人数 | 种子 | 不同装置题 | V 最高分 | 装置题最高分 | 两人分区同 | 原文同 | 所有 V 都与该装置题同分区的题数 | 126 份中得分改变的份数 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for key,title in [('same','同线，同一题面'),('alternate','另线，唯一解相同'),('all','合计')]:
        g=d['groups'][key]
        out.append(rd.tab([title]+[g[q] for q in ('visits','seeds','devices','v_top','device_top',
                             'partition','literal','unanimous')]+['、'.join(map(str,g['differences'])) or '—']))
    out+=['','原文按输入的五个字符逐字比较，分区允许两区互换和组内换序。一个种子可以有 X 和 Y 两道装置题。同题只计一个装置访客，若两种接法都有实访，合计再去重。表中分区同和原文同按 V 计，重复使用同一装置对照。最后一列列出逐对差异数的所有取值。','',
          '每对的最高分分组都只有一个。因此如果两位都拿满分，分区相同就是计分规则的必然结果。实际可观察的是两人有没有都做到，怎么写，以及改接另一条线后其他分区的得分是否会变。我们没有请同一位访客重来。','',
          '| 种子 | 唯一解 | 实际线 | 装置线 | 得分改变 | 留线者 | 实际提交 | 装置对照 | 实际提交 | 分区同 |',
          '|---:|---|---|---|---:|---|---|---|---|---|']
    for q in d['rows']:
        def cell(name):
            return (q[name+'_raw'] or '放弃')+' '+q[name+'_choice']
        out.append(rd.tab([q['seed'],q['target'],q['actual'],q['control'],q['changed'],sc.link(q['v']),
                           cell('v'),sc.link(q['device']),cell('device'),sc.yes(q['partition'])]))
    return '\n'.join(out+[''])


def files(h,k):
    d=gather(h,k)
    return {'PAIRED-LINKS.md':note(d),'paired-links.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
