"""Generation receipts and cumulative breakpoints derived without future generations."""
from collections import Counter
from . import world as w, metrics as m, pages, surface, baselines as ref
from .surface import require,dump

ARMS='FP'
PRICE={'F':'免费','P':'收费'}


def collect(n,strict=False):
    a=w.stage(n)
    h={}
    for k in range(1,a+1):
        h.update(pages.replay(k,strict=(k<a or strict)))
    return {k:v for k,v in h.items() if v['case']['gen']<=n}


def observation(r):
    q=m.observation(r)
    b,g=q['seed'],q['gen']
    v=r['view']
    pick=r['answer']['picks']
    edge=q['out']
    word=''.join(surface.free(v)[:2])
    first=w.decode(b,g,word)
    trial=[w.answers(r['case'],x) for x in r['tests']]
    opts=[y for z,y in trial]
    init=next(iter(trial),None)
    lexical=ref.choice(b,g,q['incoming'],v['points'],v['fee'])
    return dict(q,seq=r['info']['seq'],first=first,first_group=w.decode(b,g,'ABCDE'),
                first_wire=edge==first,first_five=q['zone']==w.decode(b,g,'ABCDE'),
                literal_first=bool(pick and pick[0]=='ABCDE'),
                first_and_copied=edge==first and q['copied'],copy_only=q['copied'] and edge!=first,
                copy_eligible=q['incoming'] is not None,trial_count=len(trial),
                rejected=r['info']['reject'],tried_origin=q['start'] in opts,
                tried_incoming=bool(q['incoming'] and q['incoming'] in opts),
                dropped_tested=bool(q['incoming'] and q['incoming'] in opts and not q['copied']),
                tried_better=any(x['score']>q['score'] for x in r['tests']),
                first_try=init,trial_diff=init is not None and init!=(q['zone'],edge),
                top=q['score']==lexical['score'],first_rule=(q['zone'],edge)==(lexical['zone'],lexical['wire']),
                below=lexical['score']-q['score'],idle_first=v['idle_first'])


def values(h,g):
    require(g in range(1,13),'cold wave')
    data={}
    for arm in ARMS:
        lines=[]
        twins=[]
        for b in w.SEEDS:
            pair=m.pair(h,b,arm,g)
            twins.append(pair)
            for z in 'XY':
                path=m.chain(h,b,arm+z,g)
                r=observation(h[w.key(g,b,arm+z)])
                pre=path['states'][:-1]
                lines.append(dict(r,path=path,
                    merge=pair['merge'],first_equal=pair['merge']==g,
                    history_equal=bool(pair['merge'] and pair['merge']<g),
                    broke=path['code_break']==g,revived=bool(r['code'] and pre and pre[-1]!=z),
                    after_loss=bool(r['code'] and path['code_break']),
                    after_merge=bool(r['code'] and pair['merge'] and pair['merge']<g),
                    inverted=r['effect'] in ('X','Y') and not r['code'],
                    recoded=bool(r['code'] and not r['same_wire']),
                    exact=path['exact'],functional=path['functional']))
        stats={k:sum(x[k] for x in lines) for k in (
            'any_wire','paid','lost','new','copied','first_wire','first_and_copied','copy_only',
            'copy_eligible','code','hit','joint','exact_joint','same_wire','broke',
            'revived','after_loss','after_merge','inverted','recoded','exact','functional',
            'trial_count','tried_incoming','dropped_tested','tried_better','trial_diff',
            'first_five','literal_first','first_rule','top','below','passive','rejected')}
        stats.update(same=sum(x['last_equal'] for x in twins),
                     merged=sum(bool(x['merge']) for x in twins),
                     remade=sum(bool(x['resplit']) for x in twins),
                     pair_code=sum(x['functional'] for x in twins),
                     pair_exact=sum(x['exact'] for x in twins))
        require(stats['code']==stats['functional']+stats['after_loss']
                and stats['functional']<=stats['same_wire']+stats['recoded']
                and stats['any_wire']+stats['lost']==28 and
                stats['new']+stats['copied']<=stats['any_wire'],'categories')
        data[arm]=dict(summary=stats,lines=lines,pairs=twins)
    return data


def tab(seq):
    return '| '+' | '.join(map(str,seq))+' |'


def report(g,data):
    out=[f'# 第 {g} 代 · 56 个出口','',
         '[事前判据](PLAN.md) · [本班每次试算与实际出口]('+w.NAMES[w.stage(g)]+'/README.md)','',
         '原线与原方向都和第零代比。连续要求前面每一步也成立。合流是同一费用、同图的两路第一次写出完全一样的状态，含同时空置。每行 28 条轨迹，组成 14 对。','',
         '| 费用 | 非空 | 入口非空 | 照接入口 | 空变有 | 当代原线 | 当代原方向 | 原线连续 | 原方向连续 | 断过又中 | 其中此前合流 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    def summaries(keys):
        for a in ARMS:
            out.append(tab([PRICE[a]]+[data[a]['summary'][k] for k in keys.split()]))
    summaries('any_wire copy_eligible copied new same_wire code exact functional after_loss after_merge')
    out+=['','| 费用 | 两路当代相同 | 曾合流 | 合过又分开 | 两路原线均连续 | 两路原方向均连续 | 付费写出 | 满分 | 放弃 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    summaries('same merged remade pair_exact pair_code paid top passive')
    out+=['','“照接”只计非空。“首对”指当代端点名单的前两位，“非首对照接”排除了二者重叠。试过未留是入口非空、有效试算出现过该线、终局换掉或留空。','',
          '| 费用 | 写首对 | 首对恰是照接 | 非首对照接 | 直接写 ABCDE | 试过输入线 | 试过未留 | 有效试算数 | 拒绝数 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    summaries('first_wire first_and_copied copy_only literal_first tried_incoming dropped_tested trial_count rejected')
    out+=['','## 逐对核验','',
          '每个方向按“起点 → 当代入口 → 当代出口”列出原编号。点进末项查看实际显示。括号内是末项能唯一指定的方向。XY 对两边都兼容，- 两边都冲突，Ø 空置。断点按方向连续性计算，首次合流按物理端点计算。','',
          '| 底图 | 费用 | X | Y | X 最早断点 | Y 最早断点 | 首次合流 | 合流后首次分开 |',
          '|---:|---|---|---|---:|---:|---:|---:|']
    for b in w.SEEDS:
        for a in ARMS:
            pair=next(x for x in data[a]['pairs'] if x['seed']==b)
            lines=[r for r in data[a]['lines'] if r['seed']==b]
            def fmt(r):
                k=r['id']
                return (f"{r['start']} → {r['incoming'] or '空'} → "
                        f"[{r['out'] or '空'} ({r['effect']})]({w.NAMES[w.stage(g)]}/{k}.md)")
            out.append(tab([f'{b:02}',PRICE[a]]+list(map(fmt,lines))+
                           [r['path']['code_break'] or '—' for r in lines]+
                           [pair['merge'] or '—',pair['resplit'] or '—']))
    return '\n'.join(out)+'\n'


def save(g,h=None):
    data=values(collect(g) if h is None else h,g)
    target=w.HERE/f'g{g:02}.md'
    content=report(g,data)
    if target.exists():
        require(target.read_text()==content,'changed cumulative report')
    else:
        with target.open('x') as f:
            f.write(content)
    return data


if __name__=='__main__':
    import sys
    n=int(sys.argv[1])
    print(dump({a:d['summary'] for a,d in save(n).items()}))
