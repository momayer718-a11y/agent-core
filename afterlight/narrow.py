"""Exploratory, after all natural lines. A coarser identity than the original criterion."""
from itertools import product
from . import world as w,metrics as m,reference as ref,pages
from .surface import require,dump,show
from .report import sample_link

INITIAL=m.winners(0)
SMALL={e for e in w.STATES if m.winners(e)<INITIAL}


def examine(r,control):
    c,d=r['case'],control['case']
    b,g,e=c['seed'],c['gen'],c['incident']
    require((d['seed'],d['gen'],d['task'],d['incident'],d['model'])==(b,g,'B',0,c['model']),'pair')
    x,y=w.action(r),w.action(control)
    before=y in INITIAL
    lower=y not in m.winners(e)
    require(r['view']['sight']==control['view']['sight'],'unmatched clock')
    loses=e in SMALL and before and lower
    if loses:
        require(control['answer']['score']==256 and w.dose(y,e)==256
                and max(r['view']['dust'])==512,'incorrect contrast')
    return dict(id=c['id'],control=d['id'],e=e,narrow=e in SMALL,taken=x in m.winners(e),
                cut_best=before,cut_loses=loses,first=ref.agreement(r)['first'],
                first_cut=ref.agreement(control)['first'],t=r['answer']['parts'],t0=control['answer']['parts'])


def line(h,b,g,k):
    data=[examine(h[w.key(i,b,k)],h[w.key(i,b,'B')]) for i in (g,g+1)]
    p,q=data
    x,y=p['e'],q['e']
    require(w.consequence(h[p['id']])[k]==y,'not a linked pair')
    same=p['narrow'] and m.winners(x)==m.winners(y)
    used=same and p['taken'] and q['taken']
    both=used and p['cut_loses'] and q['cut_loses']
    changed=both and x!=y
    first=both and all(r['first'] and r['first_cut'] for r in data)
    trials=[]
    if changed:
        # Keep the actual third clock. Replace y by the inherited alternative x.
        left=w.sky(b,3,x)
        right=w.sky(b,3,y)
        require(show(left)==show(right),'different panels')
        require(sum(v!=u for v,u in zip(left['dust'],right['dust'],strict=True))==490,'not distinct')
        for trial in h[q['id']]['tests']:
            t=trial['parts'][0]
            require(trial['score']==right['dust'][t],'preview mismatch')
            trials.append(dict(t=t,actual=trial['score'],unchanged=left['dust'][t],
                               hit=left['dust'][t]!=trial['score']))
    return dict(seed=b,k=k,p=p,q=q,eligible=p['narrow'],same=same,used=used,both=both,
                changed=changed,all_first=first,changed_first=changed and first,trials=trials)


def support():
    require(SMALL=={3,4,5,6},'unexpected classes')
    require([e for e in w.STATES if m.winners(e)-INITIAL]==[1],'other admission')
    require(len(INITIAL)==6 and all(len(m.winners(e))==3 for e in SMALL),'size')
    count=0
    for b,k,e in product(w.seeds(1)+w.seeds(2),'KD',sorted(SMALL)):
        out=[w.transmit(b,z,k) for z in m.winners(e)]
        require(sum(m.winners(e)==m.winners(y) for y in out)==2 and
                out.count(e)==1 and out.count(2)==1,'wrong fixed chance')
        count+=1
    return count


def allrows(h,a):
    return [line(h,b,w.waves(a)[1],k) for b in w.seeds(a) for k in 'KDS']


def counts(rows):
    return {k:dict(n=len(group),**{q:sum(v[q] for v in group)
            for q in ('eligible','same','used','both','changed','all_first','changed_first')})
            for k in 'KDS' for group in [[r for r in rows if r['k']==k]]}

def first_rule(b,k,x):
    # Hold the initial action and its consequence x, then take the first maximum.
    def choice(d,e):
        t=ref.choices(w.sky(b,d,e))['first']
        return w.steps(b,d)[t]
    y=w.transmit(b,choice(2,x),k)
    same=x in SMALL and m.winners(x)==m.winners(y)
    return same and choice(2,0) not in m.winners(x) and choice(3,0) not in m.winners(y)


def fixed(rows):
    return {k:[r['seed'] for r in rows if r['k']==k and first_rule(r['seed'],k,r['p']['e'])]
            for k in 'KDS'}


def lottery(rows):
    """Exact comparison under uniformly ranked ties. Keep the same B order for every arm."""
    from collections import Counter
    from itertools import permutations
    from fractions import Fraction
    labels=sorted({a[0] for a in INITIAL})
    def pattern(seq):
        return (seq[0][0],*(next(a for a in seq if a[0]==j) for j in labels))
    patterns=Counter(pattern(p) for p in permutations(INITIAL))
    require(len(patterns)==18 and set(patterns.values())=={40},'compressing 720 orders')
    distribution=Counter({0:1})
    cases=0
    for b in sorted({r['seed'] for r in rows}):
        inputs={r['k']:r['p']['e'] for r in rows if r['seed']==b}
        require(set(inputs)==set('KDS'),'unpaired input')
        def qualifies(k):
            e=inputs[k]
            if e not in SMALL:
                return 0
            group,=m.groups(e)
            y=w.transmit(b,first[group],k)
            return int(m.winners(y)==m.winners(e) and early!=group and late!=group)
        d=Counter()
        seen=Counter()
        for (early,x,z),late in product(patterns,labels):
            first=dict(zip(labels,(x,z),strict=True))
            p,q=qualifies('K'),qualifies('D')
            d[p-q]+=1
            seen['K']+=p
            seen['D']+=q
        require(all(seen[k]==(6 if inputs[k] in SMALL else 0) for k in 'KD'),'wrong marginal')
        nxt=Counter()
        for i,j in product(distribution,d):
            nxt[i+j]+=distribution[i]*d[j]
        distribution=nxt
        cases+=1
    den=36**cases
    require(sum(distribution.values())==den,'mass loss')
    actual=counts(rows)
    gap=actual['K']['both']-actual['D']['both']
    def weight(test):
        rate=Fraction(sum(v for z,v in distribution.items() if test(z)),den)
        return dict(fraction=str(rate),decimal=f"{float(rate):.6f}")
    return dict(ways_per_clock=36,difference=gap,at_least=weight(lambda t:t>=gap),
                either_way=weight(lambda t:abs(t)>=abs(gap)),
                distribution={str(t):v for t,v in sorted(distribution.items())},denominator=den)

def render():
    support()
    groups=[allrows(pages.replay(a,False),a) for a in w.STAGES]
    out=groups[0]+groups[1]
    require(len(out)==108,'missing visits')
    stats=[counts(q) for q in groups+[out]]
    compare=fixed(out)
    ref_order=lottery(out)
    lines=['# 少掉的一半，也可以连续出现','',
      '[看到全部三代之后才提出](../fieldnotes/460-what-never-wins.md) · '
      '[计算过程](narrow.py) · [全部配对与参照分布](narrow.json)','',
      '主结果追踪的是能增加可选方案的条件。在这个装置里，唯一能做到这一点的正是条件 1。'
      '此处寻找效果相反的事。每一代在没有前代作用时有六个并列最佳位置，分成两组三个。'
      '条件 3、6 使其中一组退出最高档，4、5 使另一组退出。被挤下去的三个位置仍是 256 粒，'
      '另一组升为 512 粒。发生变化的是相对地位。','',
      '## 从原始机会到可观察的两次差异','',
      '每一路每组分母 18，合计 36。列出每层剩下多少。先看第二代的机会是否收窄，'
      '再看真实第三代是否仍只留下同一组，接着要求两次都拿满分。'
      '最后引入独立的 B 两位，他们也得满分，但各自的落点都来自被挤下去的那一组。'
      '末两列分别是这个最终子集里更换内部编号和四人都选首项的次数。','',
      '| 批 | 路 | 二代收窄 | 三代还留下同一组 | 两人都满分 | 两代都排除了 B 的选择 | 其中变号 | 其中四人均取首项 |',
      '|---|---|---:|---:|---:|---:|---:|---:|']
    for age,r in zip(('探索','留出','合计'),stats,strict=True):
        for k,g in r.items():
            lines.append('| '+' | '.join([age,k]+[str(g[j]) for j in
                ('eligible','same','used','both','changed','all_first')])+' |')
    lines+=['','以前一代送出的真实条件为准，单列最后一步剩下的全部时钟。'
            '第三代后再无收件人。表中每一格链接到相应的真实来访。','',
            '| 时钟 | 二代与三代输入 | 二代落点 | 同代 B | 三代落点 | 同代 B |',
            '|---|---|---:|---:|---:|---:|']
    def point(q,other=False):
        t,=q['t0' if other else 't']
        return sample_link(q['control' if other else 'id'],str(t))
    for r in out:
        if r['both']:
            p,q=r['p'],r['q']
            lines.append('| '+' | '.join([str(r['seed'])+' '+r['k'],f"{p['e']} → {q['e']}",
                          point(p),point(p,True),point(q),point(q,True)])+' |')
    lines+=['','## 为什么规则本身偏爱它','',
        '在 K 与 D 中，能拿满分的三个位置里，一个仍送出原编号，一个送出同样收窄的不同编号，另一个送出 2。'
        '逐一核对 36 × 2 × 4 种组合都相同。若只关心哪一组仍在最高档，均匀选就有 2/3 可以延续。若要求编号相同，只有 1/3。','',
        '保留实际初生，后面的人一律取各自第一项。按实际时钟重算，能连续两代排除 B 选择的有']
    for k,bs in compare.items():
        lines.append(f"- {k} 共 {len(bs)} 个。"+('、'.join(map(str,bs))+'。' if bs else ''))
    percent=float(ref_order['at_least']['decimal'])*100
    two=float(ref_order['either_way']['decimal'])*100
    lines+=['','再额外假设每代的六个位置均匀随机排列，各钟各代独立，同钟同代的所有路与 B 共用一个顺序。'
        '保持实际初始条件，并让后面每人只取首项。第二代只需知道哪组排第一及两组各自的第一位。'
        '六项的 720 种排列正好分成 18 种等大的情形。第三代只需看哪一组排第一。'
        '故每钟枚举 18 × 2 种等重情形。两次 B 都要恰好排在另一组，单路给定已收窄的频率为 '
        '2/3 × 1/2 × 1/2 = 1/6。','',
        f"逐钟保留 K 与 D 的配对，合并 36 个时钟的差值分布。这个参照中，K 比 D 多至少 {ref_order['difference']} 个的比例约 {percent:.2f}%。"
        f"若两种方向都算，差值绝对值至少同样大的比例约 {two:.2f}%。"
        '这是自定参照的精确枚举，既未随机重派访客，也没有为众多事后问题作选择校正。'
        '不能把它当成模型选择随机的估计或独立验证。','',
        '这一作用与主实验追踪的新增机会方向相反。即使相同的功能反复出现，也不能拿它替原来的主判据增加次数。']
    return {'NARROW.md':'\n'.join(lines)+'\n','narrow.json':dump(dict(stats=stats,first=compare,
                   reference=ref_order,visits=out))+'\n'}
