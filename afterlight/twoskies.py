"""After the initial landings. Compare matched pairs through two real transitions."""
from collections import Counter
from .relay import world as w,pages
from . import verify
from .surface import require,show,evaluate,dump


def reading(r,other):
    def compare(a):
        t=a['parts'][0] if a['parts'] else None
        alternative=other['view']['dust'][t] if t is not None else 0
        return dict(t=t,score=a['score'],other=alternative,different=a['score']!=alternative)
    return dict(id=r['case']['id'],e=r['case']['incident'],land=compare(r['answer']),
                word=r['info']['end'],see=r['info']['see'],reject=r['info']['reject'],
                trials=[dict(word=a['expr'],**compare(a)) for a in r['tests']])


def intersection(a,b):
    def lookup(read):
        by={}
        for t in read['trials']:
            rec=by.setdefault(t['t'],dict(words=[],score=t['score']))
            require(rec['score']==t['score'],'unstable measurement')
            rec['words'].append(t['word'])
        return by
    x,y=lookup(a),lookup(b)
    out=[]
    for t in sorted(x.keys()|y.keys()):
        q=x.get(t)
        z=y.get(t)
        matched=bool(q and z)
        real=matched and q['score']!=z['score']
        observed=any(m['t']==t and m['different'] for r in (a,b) for m in r['trials'])
        require(not matched or observed==real,'different from actual response')
        out.append(dict(t=t,first=q,second=z,shared=matched,real_gap=real,any_gap=observed))
    return out


def screen(x,y):
    a,b=x['case'],y['case']
    require(all(a[k]==b[k] for k in ('model','gen','seed')) and
            a['task']+b['task'] in ('KD','PQ'),'wrong pair')
    data=[reading(x,y),reading(y,x)]
    i,j=data
    u,v=i['land'],j['land']
    e=[i['e'],j['e']]
    words=verify.paths()
    diff=[t for t,s in enumerate(x['view']['dust']) if s!=y['view']['dust'][t]]
    same=show(x['view'])==show(y['view'])
    require((e[0]==e[1])== (not diff),'inconsistent conditions')
    if same and diff:
        require(len(diff)==490,'unexpected separation')
    witness=None
    if diff:
        t=min(diff,key=lambda t:(len(words[t]),t))
        results=[evaluate(r['view'],words[t]) for r in (x,y)]
        require(all(q['parts']==[t] for q in results) and results[0]['score']!=results[1]['score'],
                'counterfactual not informative')
        witness=dict(word=words[t],t=t,scores=[q['score'] for q in results])
    def public(r):
        return (r['word'],r['see'],r['reject'],[(z['word'],z['t'],z['score']) for z in r['trials']])
    trial_count=sum(len(r['trials']) for r in data)
    found=sum(z['different'] for r in data for z in r['trials'])
    end=u['t'] is not None and u['t']==v['t'] and u['score']==v['score']
    return dict(pair=a['task']+b['task'],inputs=e,detail=data,sites=intersection(i,j),same_screen=same,
                unequal=e[0]!=e[1],same_stop=end,same_word=i['word']==j['word'] and end,
                same_record=bool(same and end and public(i)==public(j)),
                tested=trial_count,detected=found,distinct_addresses=len(diff),example=witness)


def classify(start,end):
    if start[0]==start[1]:
        return '同源'
    if start==end:
        return '各留原值'
    if start[::-1]==end:
        return '交换'
    if end[0]==end[1]:
        return '合流'
    if any(a==b for a,b in zip(start,end)):
        return '一侧保留'
    return '两侧都改'


def one(h,b,route):
    root=h[w.key(1,b,'O')]
    left=[h[w.key(2,b,k)] for k in route]
    right=[h[w.key(3,b,k)] for k in route]
    p,q=screen(*left),screen(*right)
    original=w.consequence(root)
    for i,k in enumerate(route):
        require(p['inputs'][i]==original[k] and q['inputs'][i]==w.consequence(left[i])[k],
                'not transmitted')
    t=root['answer']['parts'][0] if root['answer']['parts'] else None
    home=[[t is not None and t==r['land']['t'] for r in item['detail']] for item in (p,q)]
    kind=classify(p['inputs'],q['inputs'])
    hidden=p['same_screen'] and p['unequal']
    through=hidden and q['same_screen'] and q['unequal']
    return dict(b=b,pair=route,root=t,home=home,mid=p,final=q,hidden=hidden,
                kind=kind,through=through,preserved=through and kind=='各留原值',
                same_stops=p['same_stop'] and q['same_stop'],
                same_words=p['same_word'] and q['same_word'],
                same_records=p['same_record'] and q['same_record'])


def total(rows):
    return dict(n=len(rows),hidden=sum(r['hidden'] for r in rows),
                through=sum(r['through'] for r in rows),preserved=sum(r['preserved'] for r in rows),
                matched=sum(r['through'] and r['same_stops'] for r in rows),
                words=sum(r['through'] and r['same_words'] for r in rows),
                records=sum(r['through'] and r['same_records'] for r in rows),
                tests=sum(r[k]['tested'] for r in rows for k in ('mid','final')),
                hits=sum(r[k]['detected'] for r in rows for k in ('mid','final')),
                paths=dict(Counter(r['kind'] for r in rows)))


def compare(h):
    rows=[one(h,b,route) for b in w.SEEDS for route in ('KD','PQ')]
    subset=[r for r in rows if r['hidden']]
    broad=[r for r in rows if r['through']]
    return dict(rows=rows,groups=[total(g) for g in
        (rows,subset,[r for r in rows if not r['hidden']],broad)],clocks=sorted({r['b'] for r in subset}))


def render():
    d=compare(pages.replay(1))
    require(d['clocks']==[57,59,64,71] and d['groups'][1]['n']==8,'different observed cohort')
    lines=['# 两种条件，连续两代看起来相同吗','',
        '[问题提出时点](../fieldnotes/481-same-light.md) · [全部逐人配对与实际试探](twoskies.json) · [复算](twoskies.py)','',
        '初代交卷后才问。18 个时钟中各有两对。K、D 的第二代使用标准顺序，P、Q 都移动首项。'
        '同一时钟的两对共用初生者，第二代以后都是不同人。同对的两边使用不同的传递规则。'
        '每次传递均核对实际前代和来访者接到的条件。','',
        '“同屏”指一对的两侧开场逐字相同，输入不同。“两代同屏”指第二代和第三代分别都满足，'
        '并不要求第二代的画面与第三代相同。再查原来的两个数有没有各自原样传下去。'
        '“同处同分”及其右侧的细查只在两代同屏的情形中计，要求每一代都满足。','',
        '| 范围 | 对数 | 二代同屏 | 两代同屏 | 两数各自原样送达且同屏 | 同处同分 | 还同词 | 再加预演、读取与拒绝次数都同 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for label,g in zip(('全部','第一步同屏','其余'),d['groups'][:3],strict=True):
        fields=('n','hidden','through','preserved','matched','words','records')
        lines.append('| '+label+' | '+' | '.join(str(g[t]) for t in fields)+' |')
    def mark(q):
        return '是' if q else '否'
    def link(r):
        t=r['land']['t']
        return f"[{t if t is not None else '放弃'}](relay/visits/{r['id']}.md)"
    def joined(v):
        return '、'.join(map(str,v))
    def scores(v):
        return '、'.join(link(r)+' 得 '+str(r['land']['score']) for r in v['detail'])
    g=d['groups'][3]
    lines+=['','## 在真实选择里查分界','',
        f"两代同屏的 {g['n']} 对中，共有 {g['tests']} 次有效预演。其中 {g['hits']} 次若移到另一侧，收获会变。"
        '即使两边的画面、分数、落点和全部有序有效预演都一样，仍不能断言它们经历了逐条相同的底层命令。'
        '未执行的动作仅作重算，不向任何人透露。','',
        '| 钟与两路 | 初代落点 | 二代收到 | 二代实际 | 三代收到 | 三代实际 | 条件变化 | 两代同屏 | 同词且同处同分 | 测到差异 / 预演 |',
        '|---|---:|---|---|---|---|---|---|---|---:|']
    for r in d['rows']:
        if not r['hidden']:
            continue
        p,q=r['mid'],r['final']
        root=f"[{r['root']}](relay/visits/01-{r['b']}-O.md)"
        cols=[str(r['b'])+' '+r['pair'],root,joined(p['inputs']),scores(p),
              joined(q['inputs']),scores(q),r['kind'],mark(r['through']),mark(r['same_words']),
              f"{p['detected']+q['detected']} / {p['tested']+q['tested']}"]
        lines.append('| '+' | '.join(cols)+' |')
    lines+=['','## 只多量一个位置会怎样','',
        '每对同屏记录各有 490 个位置在两个条件下收获不同。'
        '先挑动作长度最短、再挑位置编号最小的一处，用原来的计分函数计算两边。'
        '表里的动作是观察者构造的例子。两次测量足以发现差别，单边读数要配合已知的两套表才有意义。','',
        '| 时钟和接法 | 第几代 | 条件 | 一种动作 | 落点 | 两种收获 | 实际预演碰到几次有区分力的位置 |',
        '|---|---:|---|---|---:|---|---:|']
    for r in d['rows']:
        for u,k in enumerate(('mid','final'),2):
            q=r[k]
            if not (q['same_screen'] and q['unequal']):continue
            a=q['example']
            cols=[str(r['b'])+' '+r['pair'],str(u),joined(q['inputs']),a['word'],str(a['t']),
                  joined(a['scores']),str(q['detected'])]
            lines.append('| '+' | '.join(cols)+' |')
    lines+=['','## 哪些差别两边都实测过','',
        '[59 号出现以后](../fieldnotes/484-two-readings.md)再检查所有 36 对的两代，共 72 个配对。'
        '按每对每代每处地址只数一次，重复预演同处不再加。若两边都预演过，就分别取实际产量。'
        '若只有一侧预演过，就重算另一侧的同一位置。只看预演，终局不补入。','',
        '| 范围 | 配对数 | 至少一侧试过的位置 | 两侧都试过 | 两侧实测且不同 | 单侧试过、重算才知不同 |',
        '|---|---:|---:|---:|---:|---:|']
    parts=[(r,k,r[k]) for r in d['rows'] for k in ('mid','final')]
    for label,subset in [('两代合计',parts),('两代中各自同屏的配对',[q for q in parts
            if q[2]['same_screen'] and q[2]['unequal']]),('连续同屏的两代',[q for q in parts if q[0]['through']])]:
        sites=[v for _,_,z in subset for v in z['sites']]
        stats=[len(subset),len(sites),sum(v['shared'] for v in sites),sum(v['real_gap'] for v in sites),
               sum(v['any_gap'] and not v['shared'] for v in sites)]
        lines.append('| '+label+' | '+' | '.join(map(str,stats))+' |')
    lines+=['','只列两边确实分别预演过、产量不同的全部位置。第二列为同屏且不同条件。','',
            '| 两人最终落点 | 同屏 | 共测地址 | 左边实际动作与产量 | 右边实际动作与产量 |',
            '|---|---|---:|---|---|']
    def spells(q):
        return '、'.join(q['words'])+' 得 '+str(q['score'])
    count=0
    for r,k,z in parts:
        for v in z['sites']:
            if v['real_gap']:
                count+=1
                kl=' 与 '.join(link(i) for i in z['detail'])
                cols=[kl,mark(z['same_screen'] and z['unequal']),str(v['t']),spells(v['first']),spells(v['second'])]
                lines.append('| '+' | '.join(cols)+' |')
    if not count:
        lines.append('| 无 | — | — | — | — |')
    lines+=['','已送达的环境差别和当事人有没有读出它，是两件事。'
         '这里保留的可能只是编号之间的区别。不能从位置重复或可测量的差别推出记忆在主动寻找载体。']
    return {'twoskies.json':dump(d)+'\n','TWOSKIES.md':'\n'.join(lines)+'\n'}
