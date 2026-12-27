"""Unpaired, order-free recovery using only a complete distance matrix."""
from functools import lru_cache
from itertools import combinations, permutations, product
import json
import sys
from . import catalog_check, draw, optimum as opt
from .surface import dump, require


def norm(bits):
    if bits[0]=='0':
        return bits
    return ''.join('1' if t=='0' else '0' for t in bits)


def cuts(n):
    return ['0'+''.join(v) for v in product('01',repeat=n-1) if '1' in v]


def metric(points):
    return tuple(tuple(sum(abs(x-y) for x,y in zip(p,q,strict=True))//2 for q in points)
                 for p in points)


def collapse(d):
    # The only information used to merge two visits is a zero distance.
    distinct=tuple(dict.fromkeys(d))
    group=tuple(distinct.index(row) for row in d)
    keeps=tuple(group.index(i) for i in range(len(distinct)))
    short=tuple(tuple(d[i][j] for j in keeps) for i in keeps)
    require(all((group[i]==group[j])==(d[i][j]==0)
                and d[i][j]==short[group[i]][group[j]]
                for i in range(len(d)) for j in range(len(d))),'bad distance matrix')
    return group,short


def raw(d):
    n=len(d)
    costs={bits:sum(d[i][j] for i,j in combinations(range(n),2) if bits[i]==bits[j])
           for bits in cuts(n)}
    out={}
    for rule in ('equal','free'):
        valid={s:v for s,v in costs.items() if rule=='free' or s.count('1')*2==n}
        best=min(valid.values(),default=None)
        winners=[s for s,v in valid.items() if v==best]
        out[rule]=dict(choices=len(valid),minimum=best,winners=winners,
                       next=min((k for k in valid.values() if k!=best),default=None))
    return out


@lru_cache(None)
def possibilities(d,options):
    # Label 0 is left, 1 right, 01 means either is legal at that point.
    group,short=collapse(d)
    k=len(short)
    supports=set()
    for images in permutations(options,k):
        if metric(tuple(entry[0] for entry in images))==short:
            supports.add(tuple(images[c][1] for c in group))
    return tuple(sorted({norm(''.join(labels)) for colors in supports for labels in product(*colors)
                          if '1' in labels and '0' in labels}))


def codes(item):
    a,b=map(lambda key:set(map(tuple,item[key])),('left','right'))
    return tuple((v,('0' if v in a else '')+('1' if v in b else '')) for v in sorted(a|b))


def compatible(d,universe):
    store={}
    support={}
    combined=set()
    for number,row in enumerate(universe,1):
        key=str(number)
        for move,item in row['moves'].items():
            p=possibilities(d,codes(item))
            if not p:
                continue
            group=support.setdefault(p,len(support))
            store.setdefault(key,{})[move]=group
            combined.add(group)
    require(combined==set(support.values()),'unknown support')
    values=[]
    for fixed in (True,False):
        accepted={}
        cases=set()
        for k,block in store.items():
            valid=[v for move,v in block.items() if not fixed or move=='25']
            if valid:
                accepted[k]=sorted(set(valid))
                cases.update(valid)
        for balanced in (True,False):
            index={i:v for v,i in support.items() if any(not balanced or s.count('1')*2==len(d) for s in v)}
            ids=[k for k,valid in accepted.items() if set(valid)&set(index)]
            partitions=sorted({s for label in cases if label in index for s in index[label]
                               if not balanced or s.count('1')*2==len(d)})
            graphs={tuple(universe[int(k)-1]['key'][:3]) for k in ids}
            values.append(dict(fixed=fixed,balanced=balanced,candidates=ids,n=len(ids),
                               graphs=len(graphs),possible=partitions))
    return dict(matches=values,proof=store,groups=list(support))


def orbits(d,partitions):
    # Ignore permutations of indistinguishable nodes and reverse the two sources together.
    group,short=collapse(d)
    blocks=range(len(short))
    sizes=tuple(group.count(b) for b in blocks)
    sym=[p for p in permutations(blocks) if tuple(sizes[i] for i in p)==sizes and
         all(short[p[i]][p[j]]==short[i][j] for i,j in combinations(blocks,2))]
    frequencies={}
    for bits in partitions:
        quantities=[[sum(b==i and label==mark for b,label in zip(group,bits,strict=True))
                     for i in blocks] for mark in '01']
        key=min(tuple(row[i] for i in p) for row in quantities for p in sym)
        word='-'.join(map(str,key))
        frequencies[word]=frequencies.get(word,0)+1
    return frequencies


def permitted(d,universe):
    ans=dict(matrix=d,objective=raw(d),catalog=compatible(d,universe))
    for row in ans['catalog']['matches']:
        row['orbits']=orbits(d,row['possible'])
    for row in ans['objective'].values():
        row['orbits']=orbits(d,row['winners'])
    return ans


def decompose(d,universe):
    group,short=collapse(d)
    autos=[p for p in permutations(range(len(short))) if
           all(short[i][j]==short[p[i]][p[j]] for i,j in combinations(range(len(short)),2))]
    return dict(whole=permitted(d,universe),distinct=permitted(short,universe),
                classes=group,automorphisms=autos)


def comparison(item,truth):
    for r in item['objective'].values():
        r['truth']=truth in r['winners'] if truth is not None else None
    for r in item['catalog']['matches']:
        r['truth']=truth in r['possible'] if truth is not None else None


def test(arms,universe):
    points=draw.shuffle('unbundled-v1:'+arms,
                        [(arm,catalog_check.read_pick(b,arm)) for b in range(1,6) for arm in arms])
    data=decompose(metric([p for _,p in points]),universe)
    truth=norm(''.join(str(arms.index(a)) for a,_ in points))
    classes=data['classes']
    colors=[set(truth[j] for j,t in enumerate(classes) if i==t) for i in range(max(classes)+1)]
    condensed=norm(''.join(next(iter(t)) for t in colors)) if all(len(t)==1 for t in colors) else None
    data.update(truth=truth,condensed=condensed)
    comparison(data['whole'],truth)
    comparison(data['distinct'],condensed)
    if arms=='AB':
        require(all(z['truth'] for z in data['whole']['catalog']['matches']),'real pair lost')
    return data


def run():
    universe=json.loads((draw.HERE/'catalog.json').read_text())['directory']
    return {key:test(key,universe) for key in ('AB','XY')}


def show(data):
    for key,t in data.items():
        print(key,t['classes'],t['automorphisms'],t['truth'],t['condensed'])
        for k in ('whole','distinct'):
            print(k,[(z['minimum'],len(z['winners']),z['truth']) for z in t[k]['objective'].values()])
            print([(z['n'],z['graphs'],len(z['possible']),z['truth'])
                   for z in t[k]['catalog']['matches']])



def render(data):
    lines=['# 只剩十份动作之间的四十五个距离','',
           '[何时提问](../../../fieldnotes/196-unbundled.md) · [五包原读法](PACKETS.md) · [五十项目录](CATALOG.md) · [全部距离与分法](unbundled.json) · [求解](unbundled.py) · [用带颜色的子图独立核算](test_unbundled.py)','',
           '第 1 至 5 组重复同一种素材。把十份不限容量的动作拆开混排，完全去掉分包、原来名称、型号和每份形状，只留一个对称矩阵。每格是两个匿名形状从大到小排列以后，逐项求差取绝对值，加总除二。只看上三角共 45 个数字，连货物分了几类也不保留。对共同打乱的十份再来一次。','',
           '## 实际距离','',
           '把混排后十份动作依次编为 1 到 10。名字只用于指出这张表里的某一行，不告诉解题者任何历史。共同打乱后的表每个位置都是零。','',
           '|  | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for i,row in enumerate(data['AB']['whole']['matrix'],1):
        lines.append(f'| {i} | '+' | '.join(map(str,row))+' |')
    lines+=['','## 不给候选，哪两组最紧','',
            '把十份分为非空两组，颠倒两组算同一个答案。把每组内所有两两距离相加，再合计两组。求和最小的全部拆法。只有“各五份”用到两边同样多这条信息。','',
            '| 记录 | 人数要求 | 可选 | 最小 | 次小 | 达到最小的分法 | 真实分组是其中之一 |',
            '|---|---|---:|---:|---:|---:|---|']
    for name,t in data.items():
        for kind,r in t['whole']['objective'].items():
            balance='各五份' if kind=='equal' else '只要求非空'
            second=r['next'] if r['next'] is not None else '无'
            lines.append(f"| {name} | {balance} | {r['choices']} | {r['minimum']} | {second} | {len(r['winners'])} | {'是' if r['truth'] else '否'} |")
    lines+=['','保留前后对应时，唯一最紧的分组是 **1、2、7、8、9** 和 **3、4、5、6、10**。分好之后才对照真实来历，正好相同。这项规则没有见过候选图。共同打乱后任意拆法都同样好。','',
            '压缩成三种相互不同的行动。第一种有 5 份，第二种 3 份，第三种 2 份。第一、第二种相距 1，第二、第三种也相距 1，两个端点相距 2。重复次数先保留时，把 3 份和 2 份放在一起，成本为 3 × 2 × 1 = 6。把 5 份和 3 份放在一起则为 15。实际还允许同一类被拆开，所有拆法都已计入。','',
            '连次数也忘掉，三个点只剩下 **1、1、2**。交换两个端点，所有距离都不变。中间一点和任何一端成组，成本都是 1。两种最好分法再也分不出先后。共同打乱的十份压缩后只剩一个点，无法分成两组。','',
            '## 合法的过去有几种','',
            '另一种读法使用前述 50 项有限目录。每人对自己的任务都拿到最高分，同一个候选和同一次交换要能解释全部十人。允许两边交出相同形状，也允许同一张表上有不同的最优形状。穷举能生成完整距离矩阵的全部拆法。下面只统计使用全部十份的结果。','',
            '| 记录 | 交换 | 两边人数 | 相容目录项 | 不同需求图对 | 十份能怎样分 | 去掉无法辨认的换位后 |',
            '|---|---|---|---:|---:|---:|---:|']
    for name,t in data.items():
        for v in t['whole']['catalog']['matches']:
            fixed='固定 2、5' if v['fixed'] else '未知'
            balance='各五份' if v['balanced'] else '均非空'
            lines.append(f"| {name} | {fixed} | {balance} | {v['n']} | {v['graphs']} | {len(v['possible'])} | {len(v['orbits'])} |")
    lines+=['','倒数第二列把十次访问当作十件分别可指认的事。末列再合并不改变整张距离表的换位以及两家整体对调。比如十份全一样，任选五份有 126 种无方向的分法，在距离表里却毫无区别。因此末列为 1 并不表示知道某一份的归属。','',
            '在未知交换、各五份时，AB 能有 56 种分法。按三种行动的件数列举其中一边，另一边用余下的，合并对称后还剩 4 种。这里仍有别于只问“哪种组内距离最小”。','',
            '| 第一种取几件 | 第二种 | 第三种 | 相应分法数 |','|---:|---:|---:|---:|']
    for key,n in sorted(data['AB']['whole']['catalog']['matches'][2]['orbits'].items()):
        lines.append('| '+' | '.join(key.split('-'))+f' | {n} |')
    lines+=['','每一项只表示至少一种可能，没有把所有可能等同于同样常见。十人来自一个事后选定的发现例。对称性和确定的计数可以复查，尚不知换一批行为后，最紧的分法是否还会对。','']
    return '\n'.join(lines)


if __name__=='__main__':
    data=run()
    show(data)
    opt.write_files({'unbundled.json':dump(data)+'\n','UNBUNDLED.md':render(data)},'--write' in sys.argv)
