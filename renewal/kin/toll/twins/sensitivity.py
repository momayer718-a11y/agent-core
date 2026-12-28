"""Vary only a hidden putative predecessor. Never rescore a visit or rerun anyone."""
from collections import Counter
from math import comb
import sys
from . import world as w, origins as o, symmetry as sy, pages, readout as rd, successors as sc
from .surface import dump, require


def count(options,field,limit):
    # Each option is one distinct removed wire, counted once regardless of how
    # many permutations witness it. A single choice applies to every arm of a seed.
    table={(0,0):(1,[])}
    for group in options:
        new={}
        for alt in group:
            for (early,total),(ways,path) in table.items():
                key=(early+int(alt['early']),total+alt[field])
                n,old=new.get(key,(0,None))
                new[key]=(n+ways,path+[alt['edge']] if old is None else old)
        table=new
    counts=Counter()
    examples={}
    for (early,hits),(ways,edges) in table.items():
        if limit is None or early==limit:
            counts[hits]+=ways
            examples.setdefault(hits,edges)
    lo,hi=min(counts),max(counts)
    actual=sum(next(a[field] for a in alt if a['authentic']) for alt in options)
    require(actual in counts,'actual profile excluded')
    return dict(actual=actual,minimum=lo,maximum=hi,low_example=examples[lo],high_example=examples[hi],
                frequencies=sorted([k,v] for k,v in counts.items()),total=sum(counts.values()))


def archive(b):
    raw=w.row(b)
    r=sy.inspect(b,'F')
    out=[]
    for image in r['images']:
        edge,z,p=image['edge'],image['zone'],image['example']
        shifted=[o.cut(p,u) for u in raw['original']]
        alternate,=[a for a in r['zones'] if a!=z]
        require(z==shifted[-1] and alternate not in shifted,'past overlaps alternative')
        require(w.display(w.present(b,'R'),p)==w.splice(r['graph'],edge),'incompatible history')
        out.append(dict(edge=edge,zone=z,other=alternate,old=shifted,mapping=p,authentic=edge==r['removed'],
                   early=rd.render(b,1,z)<rd.render(b,1,alternate)))
    require(sum(v['early'] for v in out)==2 and len(out)==4,'wrong predecessor set')
    return out


def options(b,first,later,arms):
    choices=archive(b)
    rows=[first[w.key(b,side+t)] for t in arms for side in w.SIDES]
    real=[r for r in rows if r['side']=='R']
    for alt in choices:
        z,e=alt['zone'],alt['edge']
        alt.update(physical=sum(e==r['edge'] for r in rows),
                   real_physical=sum(e==r['edge'] for r in real),
                   real_partition=sum(z==r['zone'] for r in real),
                   combined=sum(z==r['zone'] and e==r['edge'] for r in real),
                   assignment=sum(z==r['zone'] for r in rows if r['side']=='M'))
        if later is None:
            continue
        def chain(r,label):
            q=later[r['id']]
            return bool(q['strict_both'] and r['zone']==label)
        alt.update(recreate=sum(chain(r,z) for r in real),
                   invent=sum(chain(r,alt['other']) for r in real),
                   recovered=sum(chain(r,z) and r['edge']==e for r in real))
    return choices


def gather(h,k=None):
    first=sc.normalized(h)
    pairs=sc.scan(h,k)['pairs'] if k is not None else []
    later={r['id']:r for r in pairs} if k is not None else None
    out={}
    for arms in ['F','FO','B','FBO']:
        case=[options(b,first,later,arms) for b in o.MAIN]
        require(sum(a['authentic'] and a['early'] for group in case for a in group)==9,'imbalanced truth')
        fields=['physical','real_physical','real_partition','combined','assignment']
        if k is not None:
            fields+=['recreate','invent','recovered']
        details={}
        for field in fields:
            full=count(case,field,None)
            equal=count(case,field,9)
            require(full['total']==4**18 and equal['total']==2**18*comb(18,9),'different scenario count')
            details[field]=dict(all=full,balanced=equal)
        if later is not None:
            total=sum(r['strict_both'] for r in pairs if r['arm'] in arms and r['side']=='R')
            for group in ('all','balanced'):
                a,c=details['recreate'][group],details['invent'][group]
                require(all(a[x]+c[y]==total for x,y in
                    [('actual','actual'),('maximum','minimum'),('minimum','maximum')]),'missing strict chain')
        out[arms]=dict(choices=case,metrics=details)
    return out


def note(out,after):
    title='换班之后，再改一次隐藏的档案' if after else '同一批动作在多少种过去里可以叫作复原'
    filename='sensitivity-next.json' if after else 'sensitivity.json'
    doc=['# '+title,'',
         f'[提问](../../../../fieldnotes/314-four-visits.md) · [图的对称性](SYMMETRY.md) · [过程](sensitivity.py) · [完整计数和达到两端的例子]({filename})','',
         '对每个种子，只看两解图。固定所有可见名字、计分、实访答案和动作后果。把看不见的受损前那张图和档案里的分组同时做一次保持当前彩色图的置换。四种候选断线都能产生原样的受损图，每个分组对应两条。每个假设中，同一个种子的两侧及所有被比较的条件都必须共享一条假设断线。','',
         '这里变动的只有观察者对来源的假设。真实的档案只有一份，已经封存。M 在所有方案下都没有分组史。另发的 I、D、S 和外部记录不参与遮蔽，若能看到它们就可以进一步排除一些假设。不能把这些假想历史说成另有那么多次访问。','',
         '一列允许每个种子四选一，共 68,719,476,736 种。另一列强制在显示名字上，旧分组恰好有九次排在另一候选之前，共 12,745,441,280 种。这只是保留总体平衡，没固定哪九个种子。固定第一班每个种子的实际排序，就能重新判定哪一个是旧分组。','',
         '按每一项分别求最小和最大值，各项达到两端时用的前身未必相同。用动态规划按种子逐一合并，相同的“排在前面的次数、命中数”合并计数。没有将每种假设当成同样可能。','',
         '| 条件 | 指标 | 位置 | 实际档案 | 全部假设下的范围 | 保留九比九的范围 |',
         '|---|---|---:|---:|---|---|']
    labels={'physical':'两边接回原线','real_physical':'R 接回原线','real_partition':'R 选到旧分组',
            'combined':'R 两者都中','assignment':'M 选到 R 的旧分组',
            'recreate':'R 旧分组的链','invent':'R 新分组的链','recovered':'R 旧分组的链且原线回来'}
    for arms,case in out.items():
        for field in (['recreate','invent','recovered'] if after else list(labels)[:5]):
            cell=case['metrics'][field]
            denom=18*len(arms)*(2 if field=='physical' else 1)
            span=[str(q['minimum'])+' 至 '+str(q['maximum']) for q in (cell['all'],cell['balanced'])]
            doc.append(rd.tab([arms,labels[field],denom,cell['all']['actual']]+span))
    if after:
        doc+=['','此处“链”限定前人做出一份分组、接线使它独占、V 选它、N 没选它、两位后人都满分。只在 R 侧讨论这是旧的重现还是新的首次形成。这两类总数在全部换档方案中不变。无论如何更换来源的假设，真实保留与撤线者做过的事情都没有变。']
    else:
        doc+=['','两边都有过物理线，因此两边都可能接回原线。R 还可以选到自己的过去。M 只能碰上另一个世界的过去。F、O 接线免费，B 另有奖金。FO 和 FBO 分别合并相应条件。位置包括没有接线或失分。']
    return '\n'.join(doc+[''])


def files(h,k=None):
    d=gather(h,k)
    suffix='-next' if k is not None else ''
    return {'sensitivity'+suffix+'.json':dump(d)+'\n','SENSITIVITY'+suffix.upper()+'.md':note(d,k is not None)}


if __name__=='__main__':
    sy.check_files(files(pages.replay(1),pages.replay(2) if '--next' in sys.argv else None),'--write' in sys.argv)
