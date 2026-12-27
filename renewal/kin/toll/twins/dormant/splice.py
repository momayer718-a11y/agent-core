"""Counterfactual re-pairing at the first common physical state. Never mutates a visit."""
from collections import Counter
from . import world as w, metrics as m, trajectory as tr, probes, surface
from .surface import require,dump

FIELDS=('hit','code','joint','exact_joint')


def path(h,b,a,upto,flip):
    n=min(12,upto)
    cut=m.pair(h,b,a,n)['merge']
    require(cut or not flip,'cannot re-pair distinct incoming states')
    refs=[]
    previous={z:w.start(b,z) for z in 'XY'}
    for g in range(1,upto+1):
        nxt={}
        for z in 'XY':
            source=probes.other(z) if flip and g>cut else z
            for mode in (('W','E','N','Z') if g==13 else ('',)):
                receiving=a+z+mode
                donor=a+source+mode
                k=w.key(g,b,donor)
                rec=h[k]
                edge=None if mode in ('E','Z') else previous[z]
                view=w.panel(b,g,receiving,edge)
                c=rec['case']
                require(c['id']==k and c['seed']==b and c['gen']==g and c['task']==donor
                        and c['model']==w.model(b,g),'incorrect assignment')
                require(dump(view)==dump(rec['view']) and surface.show(view)==surface.show(c['view']),
                        'different visible input after re-pairing')
                # Test each actual action in this alternate wiring. Keep the recorded
                # identity and order separate from the hypothetical target label.
                for pick in rec['tests']+[rec['answer']]:
                    if pick['picks']:
                        require(dict(expr=pick['expr'],**surface.evaluate(view,pick['expr']))==pick,
                                'different score or answer')
                    else:
                        require(pick==dict(picks=[],parts=[],score=0),'invalid pass')
                zone,out=w.answers(c,rec['answer'])
                if not mode:
                    nxt[z]=out
                refs.append(dict(source=k,assigned=w.key(g,b,receiving),g=g,mode=mode,
                               count=len(rec['tests'])+1,**probes.flags(b,z,zone,out)))
        previous=nxt
    require(len({r['source'] for r in refs})==len({r['assigned'] for r in refs})==len(refs),'non-bijective')
    return refs


def convolve(terms):
    # All combinations of independently choosing either pairing at each observed cut.
    dist=Counter({0:1})
    for pair in terms:
        new=Counter()
        for x,n in dist.items():
            for y in pair:
                new[x+y]+=n
        dist=new
    require(sum(dist.values())==2**len(terms),'missing assignments')
    return dict(original=sum(vals[0] for vals in terms),exchanged=sum(vals[1] for vals in terms),
                lower=min(dist),upper=max(dist),hist={str(x):dist[x] for x in sorted(dist)})


def count(rows,g,mode,key):
    return sum(r[key] for r in rows if r['g']==g and r['mode']==mode)


def prove(h,upto):
    n=min(12,upto)
    pairs=[]
    for b in w.SEEDS:
        for arm in 'FP':
            q=m.pair(h,b,arm,n)
            kept=path(h,b,arm,upto,False)
            crossed=path(h,b,arm,upto,True) if q['merge'] is not None else None
            require(not crossed or {r['source'] for r in kept}=={r['source'] for r in crossed},
                    'lost or gained choices')
            q['movable']=bool(q['merge'] and q['merge']<upto)
            q['positions']=sum(x['source']!=x['assigned'] for x in (crossed or []))
            q['operations']=sum(x['count'] for x in (crossed or []) if x['source']!=x['assigned'])
            q['changed']=sum(x['code']!=y['code'] for x,y in zip(kept,crossed or kept,strict=True))
            q['modes']={}
            for mode in ('W','E','N','Z') if upto==13 else ('',):
                q['modes'][mode]={field:[count(data,upto,mode,field) for data in [kept,crossed or kept]]
                                  for field in FIELDS}
            pairs.append(q)
    cuts=sum(bool(t['merge']) for t in pairs)
    movable=sum(q['movable'] for q in pairs)
    require(len(pairs)==28,'pair count')
    lengths=Counter(t['merge'] for t in pairs if t['merge'])
    totals={}
    for mode in (('W','E','N','Z') if upto==13 else ('',)):
        totals[mode]={}
        for field in FIELDS:
            terms=[q['modes'][mode][field] for q in pairs if q['movable']]
            fixed=sum(q['modes'][mode][field][0] for q in pairs if not q['movable'])
            totals[mode][field]=dict(fixed=fixed,**convolve(terms))
    return dict(through=upto,merges=cuts,first_merge={str(k):v for k,v in sorted(lengths.items())},
                movable=movable,matchings=2**movable,positions=sum(p['positions'] for p in pairs),
                actions=sum(p['operations'] for p in pairs),totals=totals,pairs=pairs)


def introduction(d):
    return [f"# 第 {d['through']} 代后 · 合流处换一条来路",'',
            '只做计算，不再次调用访客。每张底图、每种价格，把 X 与 Y 第一次交出完全相同状态的位置标出来。把两路之后的整段访客记录作为两个整体，尝试交叉接上。没有合流的两路不许这样做。','',
            f"共有 {d['merges']} 对出现过这样的切口，其中 {d['movable']} 对已有后续记录。如果这几对只在最早的切口选择原接或交换一次，"
            f"就有 {d['matchings']:,} 种带历史标签的接法。逐对验证两种选择，再用整数卷积合并计数。不同底图和费用之间没有物理交接。末代若已开放，四种探测随同一支移动，直接装回的 L 不参与。",'',
            f"全部对调时，{d['positions']} 个后续席位可以改接另一条来路。核对了这些席位的面板、型号、"
            f"{d['actions']} 次有效试算及终局，分数和真实物理出口都不需要改。落定放弃也算一次终局。",'',
            '这说的是盘面与动作允许的隐含归属。原始名册、封存先后、会话身份和观察者记录能指出实际分支，它们不在访客的任务输入中。标签的接法有这么多，不等于发现这么多种互相不同的物理世界，也不表示各接法等概率。','']


def report(d):
    out=introduction(d)
    out+=['## 不改行为，只改“原来是谁”','',
          '下表只计合流切口之后已有观测的各对。原接和全交换对应两种极端接法，最少与最多允许逐对选择。分别求极值，不能假设几项极值在同一种接法上同时达到。','',
          '| 条件 | 重新核对的内容 | 原接 | 全交换 | 最少 | 最多 |','|---|---|---:|---:|---:|---:|']
    for mode,rows in d['totals'].items():
        for key,label in [('hit','分组'),('code','唯一支持方向'),('joint','同次联合'),('exact_joint','原样联合')]:
            v=rows[key]
            out.append(tr.tab([mode or '本代',label,v['original'],v['exchanged'],v['lower'],v['upper']]))
    out+=['','## 切口记录','',
          '| 图 | 费用 | 首次相同 | 之后首次不同 | 可交叉的访客 | 重核的有效动作 | 换后方向判定改变 |',
          '|---:|---|---:|---:|---:|---:|---:|']
    for q in d['pairs']:
        out.append(tr.tab([f"{q['seed']:02}",q['arm'],q['merge'] or '—',q['resplit'] or '—',
                           q['positions'],q['operations'],q['changed']]))
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    import sys
    g=int(sys.argv[1])
    print(report(prove(tr.collect(g),g)),end='')
