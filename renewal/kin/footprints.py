"""Inference from the consequences of installations. Do not look at the installed cable to predict it."""
from collections import Counter
from functools import lru_cache
import json
import sys

from . import graphs as g, meetings as mt, oracle as o, pages, readout as rr, six, world as w
from .surface import dump,require

LEVELS=('none','last','apart','together')
NAMES=dict(none='不用操作',last='仅终局',apart='全部分开',together='保留同口对应')


def raw(t):
    """Discard machine names, wire lists, offer sides and individual names."""
    rows=[]
    for q in t['tests']+([t['answer']] if t['answer']['picks'] else []):
        side,order=q['picks']
        rows.append((g.parse(t['view'][side],order),q['score']))
    return dict(rows=rows,settled=bool(t['answer']['picks']))


@lru_cache(None)
def menus():
    """Map the unlabeled demand to complete marginal histograms by shape."""
    d={}
    for code,hist in o.space()['requests'].items():
        tag=o.tag(o.unpack(int(code)))
        small={k:tuple(sorted(map(int,counts))) for k,counts in hist.items()}
        require(tag not in d or d[tag]==small,'relabelled demands changed score')
        d[tag]=small
    return d


def detached(q):
    offers=[{k for k,possible in menus()[o.tag(graph)].items() if score in possible}
            for graph,score in q['rows']]
    all_types=set(o.space()['classes'])
    last=offers[-1] if q['settled'] else all_types
    return dict(none=sorted(all_types),last=sorted(last),apart=sorted(all_types.intersection(*offers)))


def variants(shape):
    x=sorted(o.orbit(o.shape(shape)))
    require(len(x)==o.space()['classes'][shape],'incomplete orbit')
    return [(z,o.reach(z)) for z in x]


def witness(installs,query):
    needed=sorted(set((o.pack(graph),score) for graph,score in query['rows']),key=lambda p:-p[1])
    if not needed:
        return installs[0][0]
    # A high outcome typically excludes most assignments at the first comparison.
    goal,level=needed[0]
    for wires,relay in installs:
        if (wires&goal).bit_count()+(relay&goal).bit_count()!=level:
            continue
        if all((wires&q).bit_count()+(relay&q).bit_count()==v for q,v in needed[1:]):
            return wires
    return None


def check(wires,query,kind):
    links=o.unpack(wires)
    require(o.tag(links)==kind,'not this shape')
    # Alternative score implementation, independent of the packing and lookup routines.
    neigh=[set() for _ in g.N]
    for i,j in links:
        neigh[i].add(j)
        neigh[j].add(i)
    for d,score in query['rows']:
        value=sum(2 if b in neigh[a] else int(bool(neigh[a]&neigh[b])) for a,b in d)
        require(score==value,'false witness')


def decode(raws):
    """Keys are opaque handles. Membership uses only demand relations and counts."""
    estimates=[detached(q) for q in raws]
    fits=[{} for _ in raws]
    for kind in sorted(o.space()['classes']):
        installs=variants(kind)
        for i,q in enumerate(raws):
            if kind in estimates[i]['apart']:
                ans=witness(installs,q)
                if ans is not None:
                    check(ans,q,kind)
                    fits[i][kind]=ans
    return [v|dict(together=sorted(fit),witness=fit) for v,fit in zip(estimates,fits,strict=True)]


def reduce_two(u,v):
    return {k:sorted(set(u[k])&set(v[k])) for k in LEVELS}


def summarize(d):
    counts=Counter()
    for q in d:
        counts['n']+=1
        counts['missing']+=len(q['lost'])
        for k in LEVELS:
            l=len(q['answers'][k])
            counts[k+'_unique']+=l==1
            counts[k+'_total']+=l
            counts[k+'_fixed']+=sum(len(answers[k])==1 for answers in q['lost'])
            counts[k+'_robust']+=all(len(answers[k])==1 for answers in q['lost'])
    return dict(counts)


def associate(guesses,record,catalog,true,ids):
    out=dict(id=record,ids=ids,true=true,answers=guesses)
    require(all(true in guesses[k] for k in LEVELS),'original could not have occurred')
    require(all(set(guesses[j])<=set(guesses[i]) for i,j in zip(LEVELS,LEVELS[1:])),'lost nesting')
    out['lost']=[]
    for residual in catalog['by_shape'][true]:
        out['lost'].append(dict(meeting=residual,**{
            k:sorted(set(guesses[k])&set(catalog['weak'][residual])) for k in LEVELS}))
    return out


def analyze():
    history=pages.replay(strict=False)
    keys=sorted(k for k,t in history.items() if t['case']['task'] in 'DE')
    require(len(keys)==96,'need all second visits')
    queries=[raw(history[k]) for k in keys]
    predicted=decode(queries)
    # Only now look up the actual hidden shapes, membership and what to remove.
    truth={v['id']:v['kind'] for v in json.loads((w.HERE/'routes.json').read_text())['items']}
    d=mt.analyze()
    catalogue=dict(weak=d['weak'],by_shape={r['kind']:r['erased'] for r in d['rows']})
    visits={}
    for k,q,v in zip(keys,queries,predicted,strict=True):
        c=history[k]['case']
        source=w.key(c['block'],c['seed'],'N',c['arm'])
        visits[k]=associate(v,k,catalogue,truth[source],[k])|dict(query=q)
    joined={}
    for b,r in w.PAIRS:
        for a in 'AB':
            source=w.key(b,r,'N',a)
            u,v=(w.key(b,r,t,a) for t in 'DE')
            together=reduce_two(visits[u]['answers'],visits[v]['answers'])
            joined[source]=associate(together,source,catalogue,truth[source],[u,v])
    reports={'visits':summarize(visits.values()),'joined':summarize(joined.values())}
    for k in ('D','E'):
        reports[k]=summarize(v for name,v in visits.items() if name[-2]==k)
    struck=[]
    for q in six.result()['pairs']:
        for key in [q['left'],q['right']]:
            for j in joined[key]['ids']+[key]:
                s=joined[j] if j==key else visits[j]
                z=next(m for m in s['lost'] if m['meeting']==q['result'])
                struck.append(dict(id=j,source=key,true=truth[key],**z))
    return dict(visits=visits,joined=joined,stats=reports,struck=struck)


def note(z):
    out=['# 从实际试算里反推已经丢掉的实物','',
         '[先定的条件](../../fieldnotes/168-footprints.md) · [第 8 块地的两件实物](../../fieldnotes/167-opposites.md) · [逐次操作](SEARCH.md) · [全部候选和可行接线见证](footprints.json)','',
         '原来的来访者看过完整的线，但解码者拿不到。对每次有效安装，只留哪些口之间产生了需求和这次得几分。连哪边叫 A、哪边叫 B、哪个口叫 J 都不必知道。公开分数规则，候选从合法的 66 种无名线路开始。','',
         '- 仅终局沿用最后一次落定。全部分开加入所有试算，允许每一次都用不同的新编号。某件东西的分数分布只要能逐次解释得分就算相容。','- 保留同口对应要求同一个来访过程中不动线路就能逐次给出每一个分数。每种形状的所有不同装法都在搜索范围里。只要找到一种就保留，不用“更常见”替代唯一。','- 两次合读只取两份形状候选的交集。允许不同人之间任意换名，不用同一张接线。另算在原来还留下一张漏记一次的无名相遇图时，两类信息能拼回多少。','',
          '| 范围 | 读法 | 仅操作唯一 | 平均候选 | 加残图后唯一 / 所有漏法 | 每种漏法都能恢复 |',
          '|---|---|---:|---:|---:|---:|']
    for name,title in [('D','第一次展示'),('E','两边互换'),('visits','各人分读'),('joined','两次合读')]:
        row=z['stats'][name]
        for k in LEVELS:
            out.append(f"| {title} | {NAMES[k]} | {row[k+'_unique']}/{row['n']} | {row[k+'_total']/row['n']:.2f} | {row[k+'_fixed']}/{row['missing']} | {row[k+'_robust']}/{row['n']} |")
    out+=['','## 原本相撞的两件能否分开','',
          '同一配对出现相同残图的每个例子都列在下面。N 行代表两人合读，D、E 行为单独一人。每格为与残图仍相容的不同原物件数。最后一列只有在保留同口对应后才可以算。','',
          '| 访问或合读 | 残图 | 不用动作 | 仅终局 | 全部分开 | 保留对应 | 剩余形状 |',
          '|---|---|---:|---:|---:|---:|---|']
    for q in z['struck']:
        counts=' | '.join(str(len(q[k])) for k in LEVELS)
        remain='、'.join(q['together'])
        out.append(f"| [{q['id']}](live/{q['id']}.md) | {q['meeting']} | {counts} | {remain} |")
    out+=['','## 48 件逐件反推','',
          '前三列计两位来访者合并后仅看操作的剩余候选数。末三列为额外提供残图后，多少种遗漏可唯一恢复。按每种形状的原有相遇数逐项计数。','',
          '| 造线 | 后来两人 | 仅终局 | 全部分开 | 保留对应 | 仅残图 | 另加分开的试算 | 加同口对应 |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for k,v in sorted(z['joined'].items()):
        candidates=' | '.join(str(len(v['answers'][q])) for q in LEVELS[1:])
        fixed=' | '.join(str(sum(len(r[q])==1 for r in v['lost']))+'/'+str(len(v['lost'])) for q in ('none','apart','together'))
        links='、'.join(f'[{x}](live/{x}.md)' for x in v['ids'])
        out.append(f'| [{k}](live/{k}.md) | {links} | {candidates} | {fixed} |')
    out+=['','完整实物曾经存在于安装的环境里。试算足迹因此是它的另一份后果，不能证明抹掉所有后果以后还有东西能恢复它。来访者没被要求留下记录。试算数量和难度都由当事人与任务共同决定，未随机分配。这里给出的是复原信息的上界，没有测陌生来访者能否自己做出解码器。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=analyze()
    print(dump(z['stats']['joined']))
    rr.write_files({'footprints.json':dump(z)+'\n','FOOTPRINTS.md':note(z)},'--write' in sys.argv)
