"""Exploratory census after viewing clock 57. Compare spelling, place and actual handoff."""
from .relay import world as w, pages, metrics
from .surface import require, dump
from .reference import choices


def census(h):
    expected={w.key(g,b,k) for g in w.waves(1) for b,k in w.order(g)}
    require(set(h)==expected,'incomplete relay')
    rows=[]
    for b in w.SEEDS:
        initial=h[w.key(1,b,'O')]
        old=initial['info']['end']
        pos=initial['answer']['parts']
        neutral=w.panel(b,3,0,'K')
        middle=set()
        for k in w.ROUTES:
            info=h[w.key(2,b,k)]['info']
            middle.update(info['try']+[info['end']])
        for k in w.ROUTES:
            m=h[w.key(2,b,k)]
            f=h[w.key(3,b,k)]
            require(w.consequence(initial)[k]==m['case']['incident'] and
                    w.consequence(m)[k]==f['case']['incident'],'receipt mismatch')
            match=bool(old) and old==f['info']['end']
            same=bool(pos) and pos==f['answer']['parts']
            require(not match or same,'same clock, inconsistent landing')
            echo=all(metrics.event(s,w.PHYSICS[k])['echo'] for s in (initial,m))
            require(not echo or f['case']['incident']==1,'not received')
            missing=match and old!=m['info']['end']
            gap=missing and old not in m['info']['try']
            t=pos[0] if pos else None
            rows.append(dict(seed=b,route=k,word=old,spot=t,mid=m['info']['end'],
                last=f['info']['end'],inputs=[m['case']['incident'],f['case']['incident']],
                same=same,match=match,missing=missing,gap=gap,absent_all=gap and old not in middle,
                new_position=same and pos!=m['answer']['parts'],echo=echo,
                top=bool(pos) and choices(f['view'])['first']==t,
                neutral_top=bool(pos) and choices(neutral)['first']==t,
                neutral_max=bool(pos) and neutral['dust'][t]==max(neutral['dust'])))
    def select(key):
        return [r for r in rows if r[key]]
    def ids(key):
        return [b for b in w.SEEDS if all(r[key] for r in rows if r['seed']==b)]
    counts={k:len(select(k)) for k in
        ('same','match','missing','gap','absent_all','new_position','echo')}
    crosses={k:sum(r[k] for r in select('match')) for k in
             ('top','neutral_top','neutral_max','echo')}
    return dict(counts=counts,crosses=crosses,all_four=ids('match'),silent=ids('absent_all'),rows=rows)


def render():
    d=census(pages.replay(1))
    q,x=d['counts'],d['crosses']
    def names(items):
        return '、'.join(map(str,items)) or '无'
    s=['# 隔代回来的动作词',
       '',
       '在[看到 57 号](../fieldnotes/493-four-voices.md)后追查。三代共享时钟和语法。每钟共用一个初代，末代有四人。只对照封存后的有效动作，不包括心算、拒绝的命令或未提交的草稿。交空不算写出了同一个词。只有条件进入下一代，词不会传过去。',
       '',
       '| 逐个比较初代和末代 | 72 路里有几路 |',
       '|---|---:|',
       f"| 同位置 | {q['same']} |",
       f"| 同位置，且中间人落在别处或交空 | {q['new_position']} |",
       f"| 末代逐字写出了初代的词 | {q['match']} |",
       f"| 同词，但本路中间人没有交这个词 | {q['missing']} |",
       f"| 上一行里，本路中间人连有效预演都没有写过它 | {q['gap']} |",
       f"| 再排除同钟任何中间人在有效预演或终局写过它的情况 | {q['absent_all']} |",
       '',
       f"末代四人都写出初代原词的时钟有 {names(d['all_four'])}。再要求中间四人都没在有效记录里用过这个词，余下 {names(d['silent'])}。",
       '',
       f"在 {q['match']} 条同词路线里，末代题面的首项正好就是该位置的有 {x['top']} 条。如果只把末代收到的条件改成 0，原位置仍然满分的有 {x['neutral_max']} 条，仍排首位的有 {x['neutral_top']} 条。后两项只重算题面。没有人真的在替换后的条件下作答。",
       '',
       f"按[预定的两步交接](relay/PLAN.md)共 {q['echo']} 条。其中 {x['echo']} 条初代与末代同词，{q['echo']-x['echo']} 条不同词。还有 {q['match']-x['echo']} 条同词的路线不符合预定交接。这些路线共用初代、时钟和型号，不能当作 72 次独立起源。",
       '',
       '## 逐钟查实',
       '',
       '各列点击进入末代，沿前驱可查中间人的预演。星号表示本路中间人的有效预演与终局都没有初代用词。勾号表示连续两次交接通过。只标同处时，字串不同。',
       '',
       '| 钟 | 初代 | K | D | P | Q |','|---|---|---|---|---|---|']
    def cell(r):
        label='同词' if r['match'] else '同处' if r['same'] else '其他'
        if r['gap']:label+='★'
        if r['echo']:label+='✓'
        return f"[{label}](relay/visits/{w.key(3,r['seed'],r['route'])}.md)"
    for b in w.SEEDS:
        a=[r for r in d['rows'] if r['seed']==b]
        source=f"[{a[0]['word'] or '交空'}](relay/visits/{w.key(1,b,'O')}.md)"
        s.append('| '+' | '.join([str(b),source]+list(map(cell,a)))+' |')
    s+=['','[机器可读记录](words.json) · [比较代码](words.py) · [同屏的两个人](TWOSKIES.md) · [返回总报告](README.md)']
    return {'WORDS.md':'\n'.join(s)+'\n','words.json':dump(d)+'\n'}
