"""Stress the assignment of old labels using exact symmetries of the fixed graph."""
from . import world as w, probes, trajectory as tr, unlabeled
from .surface import require
from .. import symmetry, origins as source, world as earlier


def fixed(b):
    return {c:w.row(b)[c] for c in ('red','blue')}


def symmetries(b):
    graph=fixed(b)
    permutations=sorted(symmetry.bijections(graph,graph))
    row=w.row(b)
    edges={e for e,z in row['code'].items() if z in ('X','Y')}
    require(len(edges)==4 and len(permutations)==len(set(permutations))>0,'orbit')
    for order in permutations:
        require(earlier.display(graph,order)==graph,'fixed links changed')
    result={}
    for z in 'XY':
        old=w.start(b,z)
        destinations={}
        for order in permutations:
            edge=source.rename(order,old)
            target=w.effect(b,edge)
            zone=source.cut(order,row['zones'][z])
            require(target in ('X','Y') and zone==row['zones'][target],'wrong solution')
            rec=destinations.setdefault(edge,dict(direction=target,zone=zone,example=order,ways=0))
            rec['ways']+=1
        require(set(destinations)==edges and len({x['ways'] for x in destinations.values()})==1,
                'inequivalent single-direction edges')
        result[z]=dict(start=old,images=destinations)
    return dict(seed=b,components=source.shape(**graph),permutations=len(permutations),starts=result)


def classes():
    groups=[]
    result={}
    for b in w.SEEDS:
        q=symmetries(b)
        peers=[c for c in groups if c['components']==q['components']]
        if peers:
            group=peers[0]
        else:
            group=dict(components=q['components'],seeds=[])
            groups.append(group)
        group['seeds'].append(b)
        result[str(b)]=q
    # Test every pair with actual colour-preserving bijections, in addition to signatures.
    for a in w.SEEDS:
        for b in w.SEEDS:
            witness=next(symmetry.bijections(fixed(a),fixed(b)),None)
            same=any(a in group['seeds'] and b in group['seeds'] for group in groups)
            require(bool(witness)==same and (not witness or earlier.display(fixed(a),witness)==fixed(b)),
                    'shape class mismatch')
    return dict(graphs=result,groups=groups)


def detail(rows):
    ways=unlabeled.count([unlabeled.classify(r) for r in rows])
    return dict(ways,exact=sum(r['exact_joint'] for r in rows),hit=sum(r['hit'] for r in rows))


def compute(d):
    result=classes()
    for g in result['groups']:
        for key,subset in [('only',True),('without',False)]:
            rows=[x for x in d['rows'] if (x['seed'] in g['seeds'])==subset]
            cells=g[key]={m:detail(t) for m,t in probes.groups_of(rows).items()}
            require(cells['E']['n']==cells['Z']['n'] and cells['L']['n']*2==cells['E']['n'],'population')
    return result


def heading(result):
    lines=['# 抹掉端点以后，固定底图能区分哪些过去','',
           '以下只从固定的红、蓝线计算，不看谁来做题。逐个重排十个端点，要求每条红线仍在红线集合内、每条蓝线仍在蓝线集合内。把同一重排作用在已知起点的分组和那根线。每种可能都给出一个能手动复算的换名。','',
           '14 个编号在保留颜色的换名下只有 '+str(len(result['groups']))+' 种形状。对所有底图两两查找实际对应，核对分组。先前研究的[换名程序](../symmetry.py)和[本轮复核](geometry.py)只供观察者使用。','',
           '| 图 | 形状 | 保持底图的换名数 | X 起点 | Y 起点 | 任一起点可换到 | 每个终点对应的换名数 |',
           '|---:|---:|---:|---|---|---|---:|']
    for b in w.SEEDS:
        graph=result['graphs'][str(b)]
        family=next(i for i,g in enumerate(result['groups'],1) if b in g['seeds'])
        images=graph['starts']['X']['images']
        lines.append(tr.tab([f'{b:02}',family,graph['permutations'],w.start(b,'X'),w.start(b,'Y'),
                            '、'.join(sorted(images)),next(iter(images.values()))['ways']]))
    lines+=['','每张图里，四条单向线在这个条件下相互可换。没有起点标签，单靠固定的关系形式无法从四条中唯一选出历史上那一条。给定了字母先后、过去访客的选择偏好或其他记录，预测仍可能偏向某些答案。换名计数没有把真实历史随机化。','',
            '## 每张图给一个具体替换','',
            '从 X 原线换到 Y 原线。换名的十个数字依次表示 0 到 9 要换成的编号。替换后机区若不含 0 则取其补集。每一行都同时核对红线、蓝线与对应分组。这里只动过去的标记，当前没有入口线。','',
            '| 图 | 换名 | 线 | 分组 |','|---:|---|---|---|']
    for b in w.SEEDS:
        x,y=[w.start(b,z) for z in 'XY']
        sx,sy=[w.row(b)['zones'][z] for z in 'XY']
        seq=result['graphs'][str(b)]['starts']['X']['images'][y]['example']
        lines.append(tr.tab([f'{b:02}',f'`{seq}`',x+' → '+y,sx+' → '+sy]))
    return lines


def report(d):
    lines=heading(d)
    lines+=['','## 只看某一类图，或整类拿掉','',
            '这是观察到部分末代结果后的敏感性检查。E 和 Z 都是空入口。把独立指定自己所交全保分组的线称作一种自洽结构。表内自洽计任意方向，联合还要与被分配的方向一致，原样联合再要求与起点同端点。按访问计，不把同形的图或同图多次访问当成彼此独立的世界。','',
            '| 图形范围 | 图号 | 每臂人数 | E 自洽 | Z 自洽 | E 联合 | Z 联合 | E 原样联合 | Z 原样联合 |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,tag in [('only','仅第'),('without','去掉第')]:
        for i,g in enumerate(d['groups'],1):
            v=g[name]
            q=[f'{tag} {i} 类','、'.join(f'{b:02}' for b in g['seeds']),v['E']['n']]
            lines.append(tr.tab(q+[v[a][k] for k in ['made','own','exact'] for a in 'EZ']))
    lines+=['','图号列列出被选中或被剔除的那一类。剩余形状数很少，不外推到陌生任务。可以下载[全部换名见证和分组计数](geometry.json)复算。','']
    return '\n'.join(lines)
