"""Does a final answer match its own card better than other cards at the same seed and price?"""
from collections import Counter
from fractions import Fraction
from itertools import permutations
import sys

from . import exchange, first, pages, theory, third, world as w
from .surface import dump,require

KEYS=('KA','KB','CA','CB')
METRICS={'contacts':'保住几对','all':'保全四对','parent':'直接上代的完整分组'}
KINDS=('P','U','P-U')
PERMS=tuple(permutations(range(4)))


def value(row,z):
    held=theory.kept(row['edges'],z) if z is not None else 0
    return held,int(held==4),int(z is not None and z==row['previous'])


def describe(dist,actual,n):
    size=sum(dist.values())
    require(actual in dist and size==24**n,'assignment count')
    mean=Fraction(sum(score*count for score,count in dist.items()),size)
    return dict(lo=min(dist),actual=actual,hi=max(dist),mean=str(mean),
                excess=str(actual-mean),fixed=len(dist)==1,weights=dict(sorted(dist.items())))


def evaluate(matrix):
    require(len(matrix)==4 and all(len(r)==4 for r in matrix),'expected a 4 by 4 matrix')
    scores=[sum(matrix[i][j] for i,j in enumerate(p)) for p in PERMS]
    d=describe(Counter(scores),scores[0],1)
    require(d['mean']==str(Fraction(sum(map(sum,matrix)),4)),'unexpected reassignment average')
    # Each answer could be placed in each of the four slots. Some individual
    # scores can vary even if the sum never changes (e.g. four copies of 01234).
    d['sensitive_answers']=sum(len(set(column))>1 for column in zip(*matrix,strict=True))
    return d


def paired(p,u):
    require(len(p)==len(u)==4,'expected four pairs')
    for a,b in zip(p,u,strict=True):
        require((a['b'],a['model'],a['source'],a['edges'],a['previous'])==
                (b['b'],b['model'],b['source'],b['edges'],b['previous']),'not the same transfer')
        require(a['price']==1 and b['price']==0,'wrong prices')
    metrics={}
    for j,name in enumerate(METRICS):
        x,y=[[[value(target,r['z'])[j] for r in people] for target in people] for people in (p,u)]
        diff=[[x[i][k]-y[i][k] for k in range(4)] for i in range(4)]
        results={key:evaluate(m) for key,m in zip(KINDS,(x,y,diff),strict=True)}
        require(Fraction(results['P']['excess'])-Fraction(results['U']['excess'])==
                Fraction(results['P-U']['excess']),'paired assignment mean')
        metrics[name]=results
    return dict(seed=p[0]['b'],cards=len({v['edges'] for v in p}),
                parents=len({v['previous'] for v in p if v['previous'] is not None}),
                actions={tag:len({r['z'] for r in group}) for tag,group in [('P',p),('U',u)]},
                ids=[v['source'] for v in p],metrics=metrics)


def combine(blocks):
    total=Counter({0:1})
    for block in blocks:
        total=exchange.fold(total,block['weights'])
    d=describe(total,sum(t['actual'] for t in blocks),len(blocks))
    require(sum(Fraction(t['mean']) for t in blocks)==Fraction(d['mean']),'mean did not add up')
    d.update(fixed_seeds=sum(t['fixed'] for t in blocks),
             sensitive_answers=sum(t['sensitive_answers'] for t in blocks),
             above=sum(Fraction(t['excess'])>0 for t in blocks),
             below=sum(Fraction(t['excess'])<0 for t in blocks))
    return d


def gather(h1,h2,h3):
    data=third.read(h1,h2,h3)
    idx={r['id']:r for r in data}
    require(len(idx)==len(data)==144,'missing or duplicate cards')
    groups=[paired(*([idx[w.key(b,t+k)] for t in KEYS] for k in 'PU')) for b in w.SEEDS]
    total={name:{k:combine([g['metrics'][name][k] for g in groups]) for k in KINDS} for name in METRICS}
    for k in 'PU':
        rows=[r for r in data if r['price_code']==k]
        require(total['contacts'][k]['actual']==sum(t['held'] or 0 for t in rows)
                and total['all'][k]['actual']==sum(t['held']==4 for t in rows)
                and total['parent'][k]['actual']==sum(t['follows_parent'] for t in rows),'observed scores')
    return dict(permutations=24**len(groups),groups=groups,total=total)


def note(d):
    tab=first.tab
    out=['# 一份交件和自己的题面多吻合多少','',
         '[第三代开始前约定](../../../fieldnotes/248-placebo.md) · [原结果](THIRD.md) · [程序](reassign.py) · [全部交换分布](reassign.json)','',
         '把同种子的 KA、KB、CA、CB 四份答卷放回原处，再放到其他位置。题面上的数字到工件的对应不变，分配标签不变。同价四份答卷可排成 24 种。P 减 U 时把同题两份答卷一起移动。每次只重算交件与位置上的四对接触、直接上代的吻合。空交计零。','',
         '| 读数 | 价格 | 最低 | 实际 | 最高 | 换位平均 | 实际多出 | 总数恒定的种子 | 高于平均 | 低于平均 | 个别得分可变的答卷 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,title in METRICS.items():
        for key in KINDS:
            r=d['total'][name][key]
            out.append(tab([title,key,r['lo'],r['actual'],r['hi'],r['mean'],r['excess'],r['fixed_seeds'],
                            r['above'],r['below'],r['sensitive_answers']]))
    out+=['','接触合计最多 288 对，完整保留或还原最多 72 份。种子分母 18，答卷分母 72，差值行的一份指一对答卷。平均和差额按精确分数列出。','',
          '同样四份交件有可能放到不同题上得分变化，四份合起来却总数不变。例如每个人都交 01234，便没有办法通过交换得到更高或更低的总数。','',
          '## 每个种子比自身的交换平均多出多少','',
          '| 种子 | 清单种数 | 上代分组种数 | P 答案种数 | U 答案种数 | 保住几对 P / U | 保全四对 P / U | 完整重现 P / U |',
          '|---|---:|---:|---:|---:|---|---|---|']
    for g in d['groups']:
        out.append(tab([g['seed'],g['cards'],g['parents'],g['actions']['P'],g['actions']['U']]+[
            ' / '.join(g['metrics'][m][k]['excess'] for k in 'PU') for m in METRICS]))
    out+=['',f"18 个种子各 24 种，共 {d['permutations']:,} 种跨种子组合。每个种子的每种排列都算一次。把每组的总分频数分布卷积，另用每份答卷均摊到四个位置检查平均。答卷中若有空交，种数按另一类计，上代分组种数仅计有效分组。",'',
          '这些是对旧答卷的重算。保住更多接触可以是当前题面改变了分组方式。已经看到的四对足以产生这种作用，无法据此推断来访者知道前人或愿意为延续付费。相反，若多出零，也要先检查有没有不同题面或不同答卷可供比较。','']
    return '\n'.join(out)


def files(h1,h2,h3):
    d=gather(h1,h2,h3)
    return {'reassign.json':dump(d)+'\n','REASSIGN.md':note(d)}


if __name__=='__main__':
    theory.save(files(*(pages.replay(g) for g in w.STAGES)),'--write' in sys.argv)
