"""Read actual market choices independently of the observer's optimal assignment."""
from collections import Counter
import sys

from . import pages, graphs as g, world as w, surface, verify, readout as rr, oracle as o
from .surface import require,dump
from .readout import link


def distribution(col,kind):
    if kind=='-':
        return {0:40320}
    multiplicity = 40320//o.space()['classes'][kind]
    d={int(level):count*multiplicity for level,(count,_) in col[kind].items()}
    require(sum(d.values())==40320,'incomplete assignments')
    return d


def trial(info,net,p):
    side,order=info['picks']
    links=g.parse(net,surface.PORT)
    names=p['names']['A' if p['aslots']==side else 'B']
    mapped=tuple(names.index(ch) for ch in order)
    served=g.rename(links,mapped)
    graph=p['old'] if p['aslots']==side else p['broad']
    require(o.score(served,graph)==info['score'],'different realised installation')
    return dict(choice='A' if p['aslots']==side else 'B',side=side,order=order,score=info['score'])


def inspect(res,route,same):
    c=res['case']
    b,r,t,a = (c[k] for k in ('block','seed','task','arm'))
    p=w.exposure(b,r)|dict(aslots=w.offered(b,r,t,'A'))
    v=res['view']
    k=w.key(b,r,'N',a)
    q=route[k]
    kind=o.tag(g.parse(v['cable'],surface.PORT))
    require(q['kind']==kind and kind==o.tag(g.parse(v['cable'],p['names']['plug'])),'cable changed')
    home,away=(distribution(col,kind) for col in o.details(b,r,a))
    top=max(max(home),max(away))
    require(max(home)==q['home'] and max(away)==q['away'],'bad optima')
    high=[sum(n for s,n in d.items() if s>=top-1) for d in (home,away)]
    actual=res['answer']
    samples=[trial(item,v['cable'],p) for item in res['tests']]
    chosen=trial(actual,v['cable'],p) if actual['picks'] else None
    win=chosen['choice']==a if chosen else None
    source=chosen['choice'] if chosen else '-'
    best=top if not chosen else max(home if win else away)
    n=actual['score']
    require(n<=best<=top,'impossible pay')
    first=samples[0]['choice'] if samples else source
    return dict(id=c['id'],seq=res['info']['seq'],b=b,r=r,a=a,t=t,model=c['model'],
                ancestor=k,kind=kind,same=same,equal=q['equal'],free=q['free'],paid=n,
                home=q['home'],away=q['away'],peak=top,cost_offer=top-best,cost_order=best-n,
                alternative=n>max(home) if not win else n>max(away),
                choice=source,side=chosen['side'] if chosen else '-',win=win,last=chosen,
                started=first,both=len({z['choice'] for z in samples+([chosen] if chosen else [])})==2,
                unequal_support=high[0]-high[1],high=high,
                all_installs=[{str(i):n for i,n in sorted(d.items())} for d in (home,away)],
                trials=samples)


def orientation(u,v):
    if u['last'] is None or v['last'] is None:
        return 'pass'
    if u['win']==v['win']:
        require(u['choice']==v['choice'] and u['side']!=v['side'],'wrong side flip')
        return 'home' if u['win'] else 'away'
    require(u['side']==v['side'] and u['choice']!=v['choice'],'same choice with different origin')
    return u['side']


def stats(rows):
    earned=[z for z in rows if z['last']]
    strict=[z for z in earned if z['free']]
    post=[z for z in earned if z['trials']]
    return dict(n=len(rows),passed=len(rows)-len(earned),hits=sum(z['win'] for z in earned),
                picked_A=sum(z['choice']=='A' for z in earned),
                L=sum(z['side']=='L' for z in earned),strict=len(strict),
                better=sum((z['free']>0)==z['win'] for z in strict),
                top=sum(z['paid']==z['peak'] for z in earned),
                other_unreachable=sum(z['alternative'] for z in earned),
                swapped_cost=sum(z['cost_offer'] for z in earned),
                order_cost=sum(z['cost_order'] for z in earned),
                tested=len(post),changed=sum(z['started']!=z['choice'] for z in post),
                checked_both=sum(z['both'] for z in post),
                declined=sum(any(r['score']>z['paid'] for r in z['trials']) for z in post),
                exceeded=sum(all(r['score']<z['paid'] for r in z['trials']) for z in post),
                support=sum(z['unequal_support']!=0 for z in earned),
                more=sum((z['unequal_support']>0)==z['win'] for z in earned if z['unequal_support']))


def analyze(history):
    line=rr.analyze(history)
    route={q['id']:q for q in line['items']}
    equiv={(q['b'],q['r']):q['same'] for q in line['pairs']}
    rows=sorted((inspect(row,route,equiv[row['case']['block'],row['case']['seed']])
                 for row in history.values() if row['case']['task'] in 'DE'),key=lambda z:z['seq'])
    data={v['id']:v for v in rows}
    flips=[]
    for b,r in w.PAIRS:
        for a in w.ARMS:
            d,e=(w.key(b,r,t,a) for t in 'DE')
            if d not in data or e not in data:
                continue
            x,y=data[d],data[e]
            left,right=(history[k]['view'] for k in (d,e))
            require(left|dict(L=left['R'],R=left['L'])==right,'not just display order')
            flips.append(dict(ancestor=x['ancestor'],d=d,e=e,kind=orientation(x,y),free=x['free'],
                              equal=x['equal'],same=x['same'],a=x['a'],b=b,r=r))
    groups={'all':rows,'A':[z for z in rows if z['a']=='A'],'B':[z for z in rows if z['a']=='B'],
            'D':[z for z in rows if z['t']=='D'],'E':[z for z in rows if z['t']=='E'],
            'same':[z for z in rows if z['same']],'unlike':[z for z in rows if not z['same']],
            'equal':[z for z in rows if z['equal']],'unequal':[z for z in rows if not z['equal']],
            'plus':[z for z in rows if z['free']>0],'minus':[z for z in rows if z['free']<0],
            'tie':[z for z in rows if not z['free']],
            'equal_unlike':[z for z in rows if z['equal'] and not z['same']],
            'top_both':[z for z in rows if z['free']==0 and not z['same']],
            'reset':[z for z in rows if z['seq']>60]}
    groups.update({str(b):[z for z in rows if z['b']==b] for b in g.BLOCKS})
    groups.update({model:[z for z in rows if z['model']==model] for model in w.MODELS})
    groups.update({code:[z for z in rows if z['kind']==code] for code in (rr.TREE,rr.RING)})
    return dict(rows=rows,flips=flips,stats={k:stats(v) for k,v in groups.items()},
                choices=dict(Counter(f['kind'] for f in flips)))


def row_table(d):
    line=['| 分组 | 来源 / 访问 | 选原图 A | 选左 | 两侧上限不等时选较高 / 有高低 | 全局最高 |',
          '|---|---:|---:|---:|---:|---:|']
    groups=[('all','全部'),('A','来源是 A'),('B','来源是 B'),('D','首次展示'),('E','左右互换'),
            ('same','两件同形'),('unlike','两件不同形'),('equal','两批造线总上限相等'),
            ('unequal','两批造线总上限不同'),('equal_unlike','上限相等且不同形'),
            ('plus','这件在来源更好'),('tie','这件双方打平'),('minus','这件在别处更好'),
            ('top_both','打平且不是同形'),(rr.TREE,'三处接满的树'),(rr.RING,'五边形带两枝')]
    groups += [(str(b),f'第 {b} 块地') for b in g.BLOCKS]+[(m,m) for m in w.MODELS]
    for k,title in groups:
        s=d['stats'][k]
        high=f"{s['better']} / {s['strict']}" if s['strict'] else '—'
        line.append(f"| {title} | {s['hits']} / {s['n']} | {s['picked_A']} | {s['L']} | {high} | {s['top']} |")
    return line


def report(d):
    s=d['stats']['all']
    f=Counter(d['choices'])
    lines=['# 接班的人究竟选了谁','',
           '[两代实际记录](live/README.md) · [观察者穷举](ROUTES.md) · [逐人明细](dock.json) · [试算和安装难度](SEARCH.md)','',
           f"96 人中 {s['hits']} 人选了当初造出这件物品的那种需求。{s['picked_A']} 人选了保留旧关系的 A 图，"
           f"{s['L']} 人选了左边，{s['passed']} 人放弃。每种来源各有一半，每件两次展示各放左、右一次。"
           '如果始终押原图或者始终选同一个位置，都能对 48 次。','',
           f"将同一件物品的两次独立访问合在一起，{f['home']} 件换位后仍两次选回来源，{f['away']} 件两次选另一侧，"
           f"{f['L']+f['R']} 件随展示位置变动，{f['pass']} 件有放弃。换位对照由不同人完成，不能解读成一个人改变主意。",'',
           f"这件物品在两批最高分不同的 {s['strict']} 次里，{s['better']} 次选了上限更高的环境。"
           f"{s['top']} 人拿到两批合计 80,640 种安装中的最高分。{s['other_unreachable']} 人拿到的分数即使穷举另一批也达不到。",'',
           '## 逐层看选择','',
           '整张图的造线上限指允许重新造任意七条线。这件实物的上限只许既有七条线交换机器，两者不要混用。A、B 可获得的收益不保证相同。行与行会重叠。相同地块的不同种子不是新的独立来历。','']
    lines+=row_table(d)
    lines+=['','## 每件物品，左右各见一次','',
            '下列 D、E 两列先记实际按键及选中的图，再记得分。“两次左/右”表示落在同一个展示位，所选关系相反。最高分的前一个是该实物在来源，后一个是在另一批。','',
            '| 造线 | 来源和另一批上限 | 首次展示 | 换位 | 结果 |',
            '|---|---|---|---|---|']
    labels={'home':'两次选来源','away':'两次选另一批','L':'两次左','R':'两次右','pass':'有放弃'}
    by={row['id']:row for row in d['rows']}
    for f in d['flips']:
        i,j=by[f['d']],by[f['e']]
        def ans(z):
            return f"[{z['side']} → {z['choice']}，{z['paid']}](live/{z['id']}.md)"
        lines.append(f"| {link(f['ancestor'])} | {i['home']}、{i['away']} | {ans(i)} | {ans(j)} | {labels[f['kind']]} |")
    return '\n'.join(lines)+'\n'


def tries(d):
    lines=['# 是选对了机器，还是恰好把线接好了','',
           '看到前 12 份租用后增加的探索。把损失分作两项。选批损失是全局最高减去所选批的上限。安装损失是所选批上限减去实得。首试与终局指第一次有效试算和最终落定，均不含无效指令。试过两批包含落定时第一次接触的那一批。','',
           '“高分装法”定义为距离该实物跨两批的最高分至多一分的所有安装。每批都有 40,320 种。只在两批高分装法数不相同的情况下看是否选了装法更多的一批。真实参与者没有穷举这些排法，也没有假定他们是在随机抽。','',
           '| 范围 | 访问 | 选批损失 | 安装损失 | 试算人数 | 两批都动过 | 从首试换批 | 不及此前试算 | 比试算都高 | 选高分装法更多 / 可比较 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k,t in [('all','全部'),('reset','第 13 份起'),('plus','来源较好'),('tie','上限相同'),('minus','另一批较好')]:
        v=d['stats'][k]
        keys='n swapped_cost order_cost tested checked_both changed declined exceeded'.split()
        lines.append('| '+t+' | '+' | '.join(str(v[q]) for q in keys)+f" | {v['more']} / {v['support']} |")
    lines+=['','## 每份租用记录','',
            '试算和落定按发生顺序写成 A 或 B 加所得分数，最后一步前有箭头。此处已换回来源图的代号。现场只显示 L 和 R。','',
            '| 访问 | 来源 | 高分装法数，来源 / 另一批 | 实际试算 → 终局 | 选批损失 | 安装损失 |',
            '|---|---|---:|---|---:|---:|']
    for z in d['rows']:
        attempts=' '.join(t['choice']+str(t['score']) for t in z['trials'])
        lines.append(f"| {link(z['id'])} | {z['a']} | {z['high'][0]} / {z['high'][1]} | "
                     f"{attempts} → {z['choice']}{z['paid']} | {z['cost_offer']} | {z['cost_order']} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    hist=pages.replay(strict=False)
    verify.audit(hist,strict=False)
    d=analyze(hist)
    print(dump(d['stats']['all']))
    print(dump(d['choices']))
    if '--partial' not in sys.argv:
        require(len(d['rows'])==96 and len(d['flips'])==48,'not done')
        rr.write_files({'dock.json':dump(d)+'\n','DOCK.md':report(d),'SEARCH.md':tries(d)},'--write' in sys.argv)
