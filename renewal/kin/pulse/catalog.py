"""Inverse lookup from the unordered pair alone or from one scalar distance.
All fifty candidate worlds are used, whether or not any visitor saw them.
"""
from collections import Counter
from itertools import product
import json
import sys
from . import draw, movement, optimum as opt, pages, world as w
from .surface import require, dump
from .. import graphs as g


def ordered(a,b):
    return tuple(sorted((tuple(a),tuple(b))))


def distance(pair):
    a,b=pair
    require(len(a)==len(b)==sum(a)==sum(b),'bad anonymous shapes')
    return sum(max(0,x-y) for x,y in zip(a,b,strict=True))


def histograms(grid):
    # Independent construction using only partial load vectors.
    n=len(grid)
    loads={(0,)*n:1}
    for row in grid:
        out=Counter()
        for j,value in enumerate(row):
            if value!=max(row):
                continue
            for state,weight in loads.items():
                next_state=state[:j]+(state[j]+1,)+state[j+1:]
                out[next_state]+=weight
        loads=out
    return {tuple(sorted(t,reverse=True)) for t in loads},sum(loads.values())


def solve(hist,table):
    items=sorted(hist)
    grid=[[table[u,v] for v in items] for u in items]
    require(sum(hist.values())==sum(table.values())==40320,'size')
    require(all(table[u,v]==table[v,u] for u in items for v in items),'involution')
    require([sum(row) for row in grid]==[hist[u] for u in items],'different marginals')
    forms,ways=histograms(grid)
    ref=opt.free(grid)
    require(forms==set(ref['forms']) and ways==ref['ways'],'optimum discrepancy')
    return sorted(forms)


def directory():
    rows=[]
    prior=json.loads((draw.HERE/'movement.json').read_text())
    baseline={tuple(t['key']):t for t in prior}
    for page in json.loads(draw.SOURCE.read_text()):
        for record in page['identical']:
            name=(page['block'],record['i'],record['j'],record['code'])
            hist={int(x):n for x,n in record['hist'].items()}
            (h1,x),(h2,y)=[movement.trajectory(name[3],g.edges(record[k]))
                           for k in ('left','right')]
            require(h1==h2==hist,'input frequency')
            require(set(x)==set(y)==set(baseline[name]['move']) and len(x)==28,'motions')
            moves={}
            for key in sorted(x):
                require(movement.distance(x[key],y[key])==baseline[name]['move'][key],'different table')
                left,right=[solve(hist,t[key]) for t in (x,y)]
                pairs=sorted({ordered(a,b) for a,b in product(left,right)})
                moves[key]=dict(left=left,right=right,pairs=pairs,
                                distances=sorted(set(map(distance,pairs))))
            rows.append(dict(key=name,moves=moves))
    rows.sort(key=lambda z:z['key'])
    require(len(rows)==len({z['key'] for z in rows})==50,'wrong number of cases')
    require(len({z['key'][:3] for z in rows})==42,'wrong number of graph pairs')
    return rows


def lookup(rows,observations,mode,known):
    require(observations and mode in ('shapes','gap'),'wrong request')
    wanted=set(observations if mode=='shapes' else map(distance,observations))
    field='pairs' if mode=='shapes' else 'distances'
    hits={}
    for number,row in enumerate(rows,1):
        moves=[k for k,z in row['moves'].items() if (not known or k=='25') and
               wanted.issubset(z[field])]
        if moves:
            hits[str(number)]=sorted(moves)
    graphs=sorted({rows[int(i)-1]['key'][:3] for i in hits})
    return dict(n=len(hits),g=len(graphs),witness=hits,graphs=graphs)


def query(rows,observations):
    d={a+'_'+b:lookup(rows,observations,a,b=='fixed')
       for a in ('shapes','gap') for b in ('fixed','any')}
    for a,b in (('shapes_fixed','shapes_any'),('gap_fixed','gap_any'),
                ('shapes_fixed','gap_fixed'),('shapes_any','gap_any')):
        for k,value in d[a]['witness'].items():
            require(set(value)<=set(d[b]['witness'][k]),'nonmonotonic erasure')
    return dict(pairs=observations,distances=list(map(distance,observations)),hits=d)


def report(rows):
    visits=pages.replay()
    shapes={}
    for k,t in visits.items():
        if t['case']['task']!='F':
            continue
        p=t['answer']['picks']
        table=t['view']['table']
        require(len(p)==len(table) and t['answer']['score']==sum(map(max,table)),'requires real optima')
        shapes[k]=opt.form(p,len(table))
    require(len(shapes)==40,'free outcomes')
    records={}
    ids={r['key']:str(i) for i,r in enumerate(rows,1)}
    for arms in ('AB','XY'):
        pairs=[]
        for b in draw.GROUPS:
            pair=ordered(*(shapes[w.key(b,'F',a)] for a in arms))
            pairs.append(pair)
            records[f'{b:02}-{arms}']=query(rows,[pair])
        records['joint-'+arms]=query(rows,pairs[:5])
    # Decode first. Only now use the source key to verify retention of the correct world.
    for tag,decision in records.items():
        block,arms=tag.split('-')
        if arms=='AB':
            expected=ids[w.CASES[1 if block=='joint' else int(block)][0]]
            require(all('25' in d['witness'][expected] for d in decision['hits'].values()),
                    'source absent')
            decision['source']=expected
    universal=sorted(set.intersection(*(set(moves) for moves in
                      records['07-AB']['hits']['gap_any']['witness'].values())))
    require(universal==['56','57','67'],'universal witness changed')
    return dict(directory=rows,records=records,universal=universal)


def describe(data):
    for key,z in data['records'].items():
        print(key,z['distances'],*(f"{v['n']}/{v['g']}" for v in z['hits'].values()))



def render(data):
    lines=['# 拿走两个候选，只留下动作或它们之间的距离','',
           '[事后问题](../../../fieldnotes/194-no-pair.md) · [原始动作](RESULTS.md) · [候选的生成](../beyond.py) · [所有相容候选与交换](catalog.json) · [重算](catalog.py) · [独立校验](catalog_check.py)','',
           '这里只分析不限容量的 40 人，他们确实都拿到最高分。把最优性也告诉读者。两人面对的两张表假设源于同一用具和同一个交换，需求图不同。实际 X、Y 组用共同重排表，这个假设并不成立，也照样查一遍，检查能否认错来历。','',
           '原目录有 50 项，每项包含同一副七线用具和一对单次分数分布完全相同的需求图。只按需求图去重还有 42 对。读者不知真来源。先告诉它交换 2、5，再准许任意一种共同交换，穷尽 28 种。只要两份动作存在一种各自最优的解释就留着该项，允许左右互换。十次双人观察不等于十种独立素材。','',
           '每格为 **可能的目录项数 / 不同图对数**。仅知形状时不知道名称和先后，但还能数出各有几类货。仅知距离时连类别数都撤走，只给两个形状排序后的绝对差总和除以二。距离为零只表示两个形状一样。五对合看要求同一项和同一交换同时解释五对，允许每次重新选同分动作。','']
    for arm,topic in [('AB','保留前后对应'),('XY','共同打乱后的反例')]:
        lines+=['## '+topic,'',
                '| 组 | 交出的两件，次序不计 | 仅知距离时的输入 | 形状，固定交换 | 形状，未知交换 | 距离，固定交换 | 距离，未知交换 |',
                '|---|---|---|---:|---:|---:|---:|']
        for tag,t in data['records'].items():
            b,side=tag.split('-')
            if side!=arm:
                continue
            if b=='joint':
                label='1–5 合看'
                names='见上面第 1 至 5 组'
            else:
                label='、'.join(f'[{b}-F{a}](live/{b}-F{a}.md)' for a in side)
                names=' 与 '.join(map(opt.label,t['pairs'][0]))
            dist='，'.join(map(str,t['distances']))
            ns=[f"{v['n']} / {v['g']}" for v in t['hits'].values()]
            lines.append('| '+' | '.join([label,names,dist]+ns)+' |')
        lines+=['']
    lines+=['## 为什么第 7 组既能唯一找到，又能全部符合','',
            '保留前后对应的两份都是 5+3+3+2+1。限定在目录中，只有一项能让这两个形状同时最优。若只知道它们一样，交换 2、5 的条件下有 19 项符合。连换的是哪两个口也忘掉，50 项全能符合。每个候选可以选不同的交换，候选内部两张图必须使用同一交换。逐一取交集还发现，共有 5 与 6、5 与 7、6 与 7 三种交换，对 50 项中的每一项都容许同形。','',
            '对照中，7 对打乱结果用两个形状能找到某些目录里的替代来历，其余 3 对一种也找不到。若只保留“相同”，所有打乱结果也都能兼容全部 50 项。两份动作一致和两段历史相同是两件不同的事。','',
            '## 目录和限制','',
            '目录从 1 编号。图号沿用各块地内从 0 开始的规范形次序。表中最末一列列出能在两图上给出至少一对同形最优动作的交换数。从已知相容项数不能推出命中概率。若把非最优、目录外的任务或另一套计价也容许进来，候选还可能增加。','',
            '| 项 | 地块 | 图对 | 用具 | 可同形的交换数 / 28 |',
            '|---:|---:|---|---|---:|']
    for number,row in enumerate(data['directory'],1):
        b,i,j,code=row['key']
        n=sum(0 in t['distances'] for t in row['moves'].values())
        lines.append(f'| {number} | {b} | {i}、{j} | {code} | {n} |')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    detail=report(directory())
    describe(detail)
    opt.write_files({'catalog.json':dump(detail)+'\n','CATALOG.md':render(detail)},'--write' in sys.argv)
