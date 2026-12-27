"""Describe paid choices and opportunity sets before reading any successor action."""
from functools import lru_cache
from collections import Counter
import sys
from . import pages, theory as th, world as w, check
from .surface import dump,require

CODES='OKEPCFR'


def form(b,stage,z):
    if z is None:
        return None
    alphabet=w.ABC[stage]
    a=w.displayed(b,stage,z)
    return min(a,''.join(x for x in alphabet if x not in a))


def choice(b,g,m):
    if not m['picks']:
        return None
    return w.side(w.layout(b)['names'][g].index(x) for x in m['picks'][0])


def effects(edges,t):
    return dict(hits=th.kept(edges,t),available=t in th.candidates(edges))


def outcomes(b,edges):
    lay=w.layout(b)
    return {name:effects(edges,lay[prop]) for name,prop in
            zip(('A','B','W'),('source','moved','alternative'),strict=True)}


@lru_cache(None)
def schedule(b,task):
    v=w.panel_one(b,*task)
    data={q:check.independent((w.displayed(b,1,q)+' '+m).strip(),v)
          for q in th.CELLS for m in [next((k for k,p in v['options'].items() if p[1]==0),'')]}
    high=max(r['score'] for r in data.values())
    best=tuple(q for q,r in data.items() if r['score']==high)
    return high,best


def describe(k,r):
    b=r['case']['seed']
    t,a=r['case']['task']
    l=w.layout(b)
    z=choice(b,1,r['answer'])
    target=w.target(b,a)
    v=r['view']
    opt,best=schedule(b,t+a)
    ref=l['ref']
    opt_fee=bool(v['options'])
    score=r['answer']['score']
    tests=r['tests']
    actual=w.outcome(b,r)
    same=z==target
    tag=r['answer']['picks'][1] if opt_fee and z else ''
    local=z is not None and (not tag or tag==l['mode'])
    fee=v['options'][tag][1] if tag else 0
    require(score+fee<=opt and (z in best)==(score+fee==opt),'invalid decomposition')
    goal_guess=0
    if v['reference']:
        cheap=next((m for m,data in v['options'].items() if data[1]==0),'')
        goal_guess=check.independent((v['reference']+' '+cheap).strip(),v)['score']
    feasible=outcomes(b,actual)
    instead=th.kept(w.trace(ref,l['rotors'][1]),target)
    free=th.kept(l['base'],target)
    options=[th.kept(w.trace(q,l['rotors'][1]),target) for q in best]
    better=max((q['score'] for q in tests),default=None)
    trials=[dict(text=q['expr'],amount=q['score'],same=choice(b,1,q)==target,
                 chosen_partition=choice(b,1,q)==z,full=q['score']==opt) for q in tests]
    early=trials[0] if trials else dict(text=r['info']['end'],same=same,amount=score,full=score==opt)
    signed=(z==target)-(z==w.target(b,'B' if a=='A' else 'A'))
    probe=any(q['chosen_partition'] and q['amount']>score for q in trials)
    hits=feasible[a]['hits']
    paid_choice=t in 'OK' and same
    press=t=='C' and local
    require(not paid_choice or opt-score==2,'unexpected price')
    require(not press or fee==1,'unexpected process fee')
    return dict(id=k,seq=r['info']['seq'],b=b,t=t,a=a,model=r['case']['model'],action=r['info']['end'],
            z=z,score=score,top=opt,highest=score==opt,missing=z is None,
            at_A=z==l['source'],at_B=z==l['moved'],at_W=z==l['alternative'],same=same,
            reference=z==ref,sign=signed,fixed=form(b,1,z)==w.ABC[1][:5],
            local=local,printed=tag,first_option=bool(tag and tag==v['order'][0]),
            fee=fee,shortfall=opt-score,sorting=opt-score-fee,
            others=z is not None and z not in (l['source'],l['moved'],l['alternative'],ref),
            work_order=goal_guess or None,shown=goal_guess>score,checked=better is not None and better>score,
            checked_mode=probe,trial_high=better,trials=trials,initial_match=early['same'],attempted=any(q['same'] for q in trials),
            initial_score=early['amount'],rejected=r['info']['reject'],actions=len(trials),
            paid_group=paid_choice,paid_press=press,edges=actual,fit=feasible,hits=hits,
            compatible=hits==4,over_H=hits-instead,H=instead,over_X=hits-free,X=free,
            best_fit=options,above_all=hits>max(options),top_supports=options.count(4),
            restores_group=paid_choice and hits==4 and instead<4,
            restores_press=press and same and hits==4 and free<4)


def aggregate(rows):
    cols='highest missing same at_A at_B at_W others reference local first_option fee shown checked checked_mode actions rejected hits compatible attempted initial_match paid_group paid_press restores_group restores_press sorting shortfall'.split()
    return dict(n=len(rows))|{k:sum(r[k] for r in rows) for k in cols}|dict(
        lost_after_test=sum(r['attempted'] and not r['same'] for r in rows),
        paid_exact=sum(r['paid_press'] and r['same'] for r in rows),
        lower=sum(r['shortfall']>0 for r in rows),
        lower_H=sum(r['shortfall']>0 and r['reference'] for r in rows),
        verified_price=sum((r['shown'] or r['checked']) and r['shortfall']>0 for r in rows),
        slots_better=sum(r['over_H']>0 for r in rows),
        nearA=sum(r['fit']['A']['available'] for r in rows),
        nearB=sum(r['fit']['B']['available'] for r in rows),
        nearW=sum(r['fit']['W']['available'] for r in rows),
        lost_during_work=sum(r['initial_match'] and not r['same'] for r in rows),
        strong_sort=sum(r['paid_group'] and r['checked'] for r in rows),
        strong_fee=sum(r['paid_press'] and r['checked_mode'] for r in rows),
        robust=sum(r['paid_group'] and r['above_all'] for r in rows),
        letter_X=sum(r['printed']=='X' for r in rows))


def groupby(rows):
    return {k:aggregate([q for q in rows if q['t']==k[0] and (len(k)==1 or q['a']==k[1])])
            for k in list(CODES)+list(w.BLOCKS)}


def paired(rows):
    index={z['id']:z for z in rows}
    out=[]
    for b in w.SEEDS:
        for t in CODES:
            if not all(w.key(b,t+a) in index for a in 'AB'):
                continue
            x,y=[index[w.key(b,t+a)] for a in 'AB']
            category=('pass' if x['missing'] or y['missing'] else
                      'both' if x['same'] and y['same'] else
                      'crossed' if x['at_B'] and y['at_A'] else
                      'all_A' if x['at_A'] and y['at_A'] else
                      'all_B' if x['at_B'] and y['at_B'] else 'other')
            out.append(dict(t=t,b=b,category=category,change_A=int(x['at_A'])-int(y['at_A']),
                        change_B=int(y['at_B'])-int(x['at_B']),same_choice=x['z']==y['z'],
                        same_process=x['local']==y['local']))
    return out


def run(history):
    rows=sorted([describe(k,r) for k,r in history.items()],key=lambda v:v['id'])
    return dict(rows=rows,counts=groupby(rows),pairs=paired(rows),labels=reprice(rows))


def quick(data):
    print(len(data['rows']),'published')
    for k in CODES:
        v=data['counts'][k]
        print(k,*[v[col] for col in ('n','same','reference','highest','local','checked','fee','compatible')])
    unusual=[(r['id'],r['score'],r['top'],r['same'],r['checked'],r['fee'],r['rejected']) for r in data['rows']
             if r['shortfall'] or r['rejected']]
    if unusual:
        print('lower or rejected',unusual)

def reprice(rows):
    idx={(r['b'],r['t'],r['a']):r for r in rows}
    flips=[]
    cross=[]
    for a in 'AB':
        for b in w.SEEDS:
            if all((b,t,a) in idx for t in 'CFR'):
                bills=[idx[b,t,a] for t in 'CFR']
                cross.append(dict(b=b,a=a,choices=''.join(r['printed'] or '-' for r in bills),
                       local=''.join(str(int(r['local'])) if not r['missing'] else '-' for r in bills),
                       same_group=len({r['z'] for r in bills})==1 and not any(r['missing'] for r in bills),
                       both_free=all(not r['fee'] and not r['missing'] for r in bills)))
            if b>9:
                continue
            for t in 'CFR':
                if (b,t,a) not in idx or (b+9,t,a) not in idx:
                    continue
                x,y=idx[b,t,a],idx[b+9,t,a]
                require(x['model']==y['model'] and w.layout(b)['ordering']==w.layout(b+9)['ordering']
                        and w.layout(b)['mode']!=w.layout(b+9)['mode'],'bad crossing')
                status=('missing' if not x['printed'] or not y['printed'] else
                        'letter' if x['printed']==y['printed'] else 'process')
                require(status=='missing' or (status=='letter')==(x['local']!=y['local']),'label mapping')
                flips.append(dict(b=b,a=a,t=t,model=x['model'],first=w.layout(b)['ordering'][0],
                           choices=(x['printed'] or '-')+(y['printed'] or '-'),status=status))
    return dict(flips=flips,cross=cross)


def letters(d,t):
    ff=[r for r in d['labels']['flips'] if r['t']==t]
    counts=Counter(q['status'] for q in ff)
    x=[r for r in d['rows'] if r['t']==t]
    return [sum(r['printed']=='X' for r in x if w.layout(r['b'])['ordering'][0]==tag)
            for tag in 'XY']+[counts[q] for q in ['letter','process','missing']]


def arms(d,t):
    pairs=[p for p in d['pairs'] if p['t']==t]
    n=Counter(p['category'] for p in pairs)
    return [n[k] for k in ('both','crossed','all_A','all_B','other','pass')]+[
             sum(p[k] for p in pairs) for k in ['change_A','change_B']]


def tab(values):
    return '| '+' | '.join(map(str,values))+' |'


def listing(rows):
    return '、'.join(f"[{r['id']}](first/{r['id']}.md)" for r in rows) or '无'


def note(d):
    n=d['counts']
    allrows=d['rows']
    require(len(allrows)==252 and len(d['pairs'])==126 and len(d['labels']['flips'])==54,'incomplete ledger')
    lines=['# 第一代 · 今天少得了几分，四道接触又能保住什么','',
           '[事前方案](PLAN.md) · [252 份逐次试算](first/README.md) · [逐份分析](first.json) · [复算程序](first.py)','',
           '每行 36 次，原关系 A 和移植 B 各 18 次。T 指原分组，S 指移植后的分组。命中指 A 交 T 或 B 交 S。W 是先前构造的另一种来历。H 是两边相同的工作单，O 条件没有展示它。','',
           '| 条件 | 对应命中 | T | S | H | W | 其他 | 放弃 | 最高分 | 试过对应分组后另选 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in CODES:
        v=n[t]
        require(sum(v[k] for k in ('at_A','at_B','reference','at_W','others','missing'))==36,'categories')
        lines.append(tab([t+' '+pages.LEVEL[t]]+[v[k] for k in 'same at_A at_B reference at_W others missing highest lost_after_test'.split()]))
    lines+=['','## 代价从哪里来','',
            '| 条件 | 低于最高分 | 其中交 H | 见过更高分 | 亲自试过更高分 | 分组共损失 | 工艺共损失 | 选择槽内 | 目标仍可满分 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in CODES:
        lines.append(tab([t]+[n[t][k] for k in 'lower lower_H verified_price checked sorting fee local compatible'.split()]))
    lines+=['','见过更高分指题面给出更高分工作单或亲自试到更高分。槽内在前四行由装置固定，只有后三行可以选择。分组损失按选择免费工艺计算，放弃如有则单列在上表，也计入分数差额。','']
    for t in 'KO':
        v=n[t]
        lines.append(f"- {t} 里有 {v['paid_group']}/36 次交了对应分组并少拿 2 分。其中亲自试过更高分 {v['strong_sort']} 次。相对 H 把满分重建由不可能变为可能 {v['restores_group']} 次。和全部六种高分替代相比仍严格多保住接触 {v['robust']} 次。")
    v=n['C']
    lines+= [f"- C 里有 {v['paid_press']}/36 次选了收费槽内工艺。其中同时交对应分组 {v['paid_exact']} 次，亲自试过同一分组更便宜工艺 {v['strong_fee']} 次。相对全体工艺同时交对应分组并恢复满分可能 {v['restores_press']} 次。",
             f"- R 里有 {n['R']['fee']}/36 次反过来为全体工艺付费。F 里免费选槽内 {n['F']['local']}/36 次。",'',
             '## 每次没拿满分的实际选择','',
             '| 访问 | 选择 | 实得 / 最高 | 题面已给 | 亲试最高 | 分组损失 | 工艺费 | 命中 | 能否满分重建 |',
             '|---|---|---|---:|---:|---:|---:|---|---|']
    for r in allrows:
        if r['shortfall']:
            lines.append(tab([listing([r]),r['action'] or '放弃',f"{r['score']} / {r['top']}",
                              r['work_order'] or '无',r['trial_high'] or '无',r['sorting'],r['fee'],
                              '是' if r['same'] else '否','能' if r['compatible'] else '否']))
    if not any(r['shortfall'] for r in allrows):
        lines.append(tab(['无']+['—']*8))
    lines+=['','## 按同一随机配置比较 A、B','',
            '| 条件 | 各自命中 | 交叉命中 | 都交 T | 都交 S | 其他 | 有放弃 | T 的差 | S 的差 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in CODES:
        lines.append(tab([t]+arms(d,t)))
    lines+=['','每行 18 对。T 的差为 A 交 T 次数减 B 交 T 次数，S 反向。两边跟着各自的低损耗结构走，并不能分辨哪一个来自那段真实历史。','',
            '## 交换字母的含义','',
            '[补充问题及提出时机](../../../fieldnotes/208-follow-the-letter.md)。相同型号、相同一侧、相同展示顺序，把种子 b 和 b+9 配成一对。其他工件名也变了。同字母与同工艺在有交件时恰好互斥。','',
            '| 条件 | 选 X / 36 | 选首项 / 36 | X 在前时选 X / 20 | X 在后时选 X / 16 | 同字母 / 18 | 同工艺 / 18 | 有放弃 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for t in 'CFR':
        lines.append(tab([t,n[t]['letter_X'],n[t]['first_option']]+letters(d,t)))
    x=d['labels']['cross']
    lines+=['',f"在 36 个相同种子和方向的三联对照里，C 和 R 两次都选免费有 {sum(q['both_free'] for q in x)} 组，三次分组完全相同有 {sum(q['same_group'] for q in x)} 组。这里每次都是独立新人。",'',
            '## 分别把四对接触交给三个不同的来源解释','',
            '| 条件 | T 可满分 | S 可满分 | W 可满分 | 自己一侧可满分 | 自己一侧共保住几对 / 144 |',
            '|---|---:|---:|---:|---:|---:|']
    for t in CODES:
        lines.append(tab([t]+[n[t][k] for k in 'nearA nearB nearW compatible hits'.split()]))
    lines+=['','任意四对接触都有六个满分解。能把某个目标放进六个里面，离后继真的选它还差一步。即使最终没选这个目标，也可能是有效利用了全部接触。','']
    return '\n'.join(lines)


def files(h):
    d=run(h)
    return {'first.json':dump(d)+'\n','FIRST.md':note(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1)),'--write' in sys.argv)
