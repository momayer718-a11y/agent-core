"""Compare prices only when every other displayed field and assigned label match."""
from . import world as w, channel as c, trajectory as tr
from .surface import require


def compute(h):
    obs=[]
    for g in range(1,13):
        for b in w.SEEDS:
            for z in 'XY':
                q=c.costs(h,g,b,z)
                if q['direct']:
                    obs.append(dict(q,model=w.model(b,g)))
    def count(rows):
        q=c.prices(rows)['any']
        q['net']=q['free']-q['paid']
        return q
    def summarize(rows):
        main=count(rows)
        by={str(b):count([r for r in rows if r['seed']==b]) for b in w.SEEDS}
        n=main['n']
        require(all(x['n'] for x in by.values()),'missing base')
        omit=[(main['net']-x['net'])/(n-x['n']) for x in by.values()]
        return dict(all=main,base=by,low=min(omit),high=max(omit))
    result={k:summarize([q for q in obs if k=='all' or q['gen']==1]) for k in ('all','first')}
    result['other_models']=count([q for q in obs if q['model']!='gpt-6-luna'])
    result['raw']=obs
    result['exception']=[]
    for g in range(1,13):
        for b,t in w.order(g):
            k=w.key(g,b,t)
            q=tr.observation(h[k])
            if q['copied'] or q['paid']:
                result['exception'].append(dict(id=k,price=int(q['paid']),model=q['model'],
                      before=q['incoming'],after=q['out'],meaning=q['effect'],target=q['target'],
                      start=q['start'],points=q['score'],rank=c.rank(b,g,q['out']),
                      better=q['tried_better'],tested=bool(q['trial_count'])))
    stats=c.compute(h)
    result['comparisons']={k:stats[k]['comparison'] for k in ('one','later')}
    return result


def report(data):
    def link(k):
        return f"[{k}]({w.NAMES[w.stage(int(k[:2]))]}/{k}.md)"
    a,b=data['all'],data['first']
    tab=tr.tab
    rows=['# 同一入口，只把写线的价格从零改为一分','',
          '同一底图、原方向与世代，实际入口相同才配对。逐字段核对，型号、换名、说明顺序和任务内容全部相同，只有费用不同。F、P 是两次分别完成的访问。每人仅看见自己的条件。第一代所有入口都能配上，随后能否配上还与前面的操作有关。','',
          '| 范围 | 配成几对 | 都写 | 只免费写 | 只收费写 | 都空 | 免费多写 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    def line(label,q):
        rows.append(tab([label]+[q[k] for k in ('n','both','free','paid','neither','net')]))
    line('全部',a['all'])
    line('仅第一代',b['all'])
    line('除 6 Luna 以外',data['other_models'])
    for seed,r in a['base'].items():
        line('图 '+seed.zfill(2),r)
    rows+=['',f"每次去掉一张底图，免费多写的比例差为 {a['low']*100:.1f} 到 {a['high']*100:.1f} 个百分点。只看第一代为 {b['low']*100:.1f} 到 {b['high']*100:.1f} 个百分点。它们是删除单图的敏感范围。按型号剔除是见过四次支付之后的额外检查。", '',
           '## 付过费的每一份，以及照接入口的每一份','',
           '只要出口有线，P 就会扣一分，不限于保留旧线。照接仅表示非空端点与当代入口相同。序位是按当代可见字母给六根线排序。看过更优方案只统计有效试算实际给出的分。','',
           '| 访问 | 型号 | 费用 | 起点 | 入口 | 出口 | 序位 | 指向 | 原方向 | 分 | 试算过 | 看过更优分 |',
           '|---|---|---:|---|---|---|---:|---|---|---:|---|---|']
    for r in data['exception']:
        rows.append(tab([link(r['id']),r['model'],r['price'],r['start'],r['before'] or '空',r['after'],
                         r['rank'],r['meaning'],r['target'],r['points']]+
                         ['是' if r[k] else '否' for k in ('tested','better')]))
    rows+=['','## 只在两路有不同来线时，检查哪个前人更像本次出口','',
           '以下是观察者拿同一份实际动作与两个参照的比较。只在相同图和费用的 X 与 Y 来线不同时纳入。一位收到空，另一位收到线，也算不同，但空入口不贡献照接机会。按原顺序比较与把参照交叉比较有相同的非空机会数。没有重新叫人作答。','',
           '| 代 | 价 | 两路不同的对数 | 非空来线数 | 与自己来线相同 | 与另一支来线相同 |',
           '|---|---|---:|---:|---:|---:|']
    for phase,name in [('one','1'),('later','2–12')]:
        for arm in 'FP':
            q=data['comparisons'][phase][arm]['copy']
            rows.append(tab([name,arm]+[q[k] for k in ('pairs','opportunities','own','swap')]))
    rows+=['','每次比较保留多人共用的底图。不能把入选的配对视作独立试验，也不能从试算与终局推断有意支付的动机。所有入选对见 [price.json](price.json)，完整方向、转换与型号明细见 [channel.json](channel.json)。','']
    return '\n'.join(rows)
