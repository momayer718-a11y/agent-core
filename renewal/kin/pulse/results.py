"""Decode the bundles after settlement. Count misses and retain ties as such."""
from collections import Counter
import sys

from . import draw, pages, optimum as opt, verify, world as w
from .surface import dump,require


def decode(v,p,picks):
    n=len(p['rows'])
    require(len(picks)==n and (not v['cap'] or len(set(picks))==n),'bad pick count')
    indices=[None]*n
    for i,letter in zip(p['rows'],picks,strict=True):
        indices[i]=p['cols'][v['ports'].index(letter)]
    return tuple(indices)


def sign(x):
    return '+' if x>0 else '-' if x<0 else '='


def visit(t):
    c=t['case']
    b,m,a=(c[i] for i in ('block','task','arm'))
    v=t['view']
    plans=opt.plans(b)[m]
    own='A' if a in 'AX' else 'B'
    alt='B' if own=='A' else 'A'
    best=plans['X' if a=='Y' else a]
    p=w.pairing(b)
    ans=t['answer']
    z=dict(id=c['id'],seq=t['info']['seq'],b=b,m=m,a=a,model=c['model'],own=own,
           score=ans['score'],top=best['top'],optimal=False,ways=best['ways'],
           trials=len(t['tests']),rejected=t['info']['reject'],expr=t['info']['end'],
           trial_max=max((q['score'] for q in t['tests']),default=None),shape=None,assignment=None,
           distances=None,margin=None,match='pass',scores=None,gap=None)
    if not ans['picks']:
        require(t['info']['end'] is None,'missing assignment')
        return z
    points=decode(v,p,ans['picks'])
    n=len(points)
    shape=opt.form(points,n)
    require(shape==opt.form(ans['picks'],n) and (m!='C' or shape==(1,)*n),'shape')
    scores={k:opt.cross(table,points) for k,table in p['raw'].items()}
    require(scores[a]==ans['score']<=best['top'],'score')
    if scores[a]==best['top']:
        require(shape in best['forms'],'missing optimum')
    d={k:opt.dist(shape,plans[k]['forms']) for k in 'AB'}
    margin=d[alt]-d[own]
    return z | dict(shape=shape,assignment=points,optimal=scores[a]==best['top'],
                    distances=d,margin=margin,match=sign(margin),scores=scores,
                    gap=scores[own]-scores[alt])


def pair(x,y):
    require((x['a'],y['a']) in (('A','B'),('X','Y')) and
            x['b']==y['b'] and x['m']==y['m'],'bad pairing')
    z={'kind':x['a']+y['a'],'b':x['b'],'m':x['m'],'ids':[x['id'],y['id']],
       'relation':'pass','indexed':None,'net':None,'advantage':None,'form_distance':None,
       'same_indexed_action':None,'both_top':x['optimal'] and y['optimal']}
    if None in (x['shape'],y['shape']):
        return z
    dist=opt.dist(x['shape'],[y['shape']])
    same=x['assignment']==y['assignment']
    gap=x['gap']+y['gap']
    advantage=x['margin']+y['margin']
    counts=Counter((x['match'],y['match']))
    if dist==0:
        require(advantage==0 and counts['+']==counts['-'],'unequal judgment for same shape')
    if same:
        require(gap==0 and dist==0,'broken cancellation')
    return z | dict(relation='same' if not dist else 'different',indexed=gap,
                    net=counts['+']-counts['-'],advantage=advantage,
                    form_distance=dist,same_indexed_action=same)


def summarize(rows,pairs):
    signs=Counter(q['match'] for q in rows)
    kind=Counter(q['relation'] for q in pairs)
    crossed=Counter(sign(q['indexed']) for q in pairs if q['indexed'] is not None)
    return dict(n=len(rows),visits=[signs[k] for k in ('+','=','-','pass')],
                net=signs['+']-signs['-'],distance=sum(q['margin'] or 0 for q in rows),
                opt=sum(z['optimal'] for z in rows),trials=sum(z['trials'] for z in rows),
                tried=sum(z['trials']>0 for z in rows),rejected=sum(z['rejected'] for z in rows),
                pairs=[kind[k] for k in ['different','same','pass']],
                indexed=[crossed[k] for k in ('+','=','-')],
                gap=sum(z['indexed'] or 0 for z in pairs),
                identical=sum(z['same_indexed_action'] is True for z in pairs))


def analyze(h):
    d={key:visit(t) for key,t in h.items()}
    pairs=[]
    effects=[]
    for b in draw.GROUPS:
        for m in 'FC':
            by={}
            for k in ('AB','XY'):
                x,y=[d.get(w.key(b,m,a)) for a in k]
                if x and y:
                    q=pair(x,y)
                    pairs.append(q)
                    by[k]=q
            if len(by)==2:
                ab,xy=by['AB'],by['XY']
                valid=ab['relation']!='pass' and xy['relation']!='pass'
                effects.append(dict(b=b,m=m,**{name:ab[name]-xy[name] if valid else None
                                               for name in ('net','advantage','form_distance','indexed')}))
    rows=sorted(d.values(),key=lambda q:q['seq'])
    stats={}
    for name,subset in [('seen',range(1,6)),('held',range(6,11)),('all',draw.GROUPS)]:
        for m in 'FC':
            for k in ('AB','XY'):
                this=[v for v in rows if v['b'] in subset and v['m']==m and v['a'] in k]
                these=[p for p in pairs if p['b'] in subset and p['m']==m and p['kind']==k]
                stats[f'{name}-{m}-{k}']=summarize(this,these)
    return dict(rows=rows,pairs=pairs,effects=effects,stats=stats)


def counts(q):
    return ' / '.join(map(str,q))


def signed(v):
    return '—' if v is None else f'{v:+}' if v else '0'


def note(data):
    stat=data['stats']
    d={q['id']:q for q in data['rows']}
    by={(q['b'],q['m'],q['kind']):q for q in data['pairs']}
    effects={(q['b'],q['m']):q for q in data['effects']}
    out=['# 只传前后对应，新动作还分得开吗','',
         '[事前判据](PLAN.md) · [全部理论最优](OPTIMUM.md) · [80 次实际操作](live/README.md) · [完整数值](results.json)','',
         '两边交换前的分布一样，交换后的分布也一样。A 和 B 保留各自的前后对应，X 和 Y 看到同一份重新配对的表。每次换一位新人。F 允许几类货共用一口，C 每口只收一类。','',
         '## 去掉所有货类和货口编号','',
         '一个货口接了几类货，按这个数字从大到小写下来。和自己这边最优形状的最短距离较小记正，一样记平，另一边较小记负。X 的隐藏来源按 A 算，Y 按 B 算。净数是正减负，距离优势是到另一边的距离减去到自己这边的距离后求和。未交不计入距离。','',
         '| 范围 | 容量 | 输入 | 正 / 平 / 负 / 未交 | 净数 | 距离优势 | 不同形 / 同形 / 缺件 | 最高分人数 | 试算人数 / 次数 | 拒绝次数 |',
         '|---|---|---|---|---:|---:|---|---:|---:|---:|']
    for name,title in [('seen','发现例 1–5'),('held','追加 6–10'),('all','合计')]:
        for m in 'FC':
            for k in ('AB','XY'):
                s=stat[f'{name}-{m}-{k}']
                out.append(f"| {title} | {m} | {k} | {counts(s['visits'])} | {signed(s['net'])} | {signed(s['distance'])} | {counts(s['pairs'])} | {s['opt']}/{s['n']} | {s['tried']} / {s['trials']} | {s['rejected']} |")
    out+=['','第 1–5 组重复同一对图，第 7、8 组两张需求图相同而用具不同。F 的最优形状集合除第 7 组完全相同，其余都没有交集。只要两边都取最高分就会出现这个分离。C 下只要合法就全是 1。不能把这两条算作主动选择。','',
          '## 每组保留与打乱并排','',
          '省去形状中的零项。括号中的加号、等号和负号表示来源判断。末两列分别是 AB 相对 XY 的净数差和距离优势差。共同打乱后两人输入逐字相同，也可以选得不一样。','',
          '| 组 | F 下的 A | B | X | Y | 净数差 | 距离优势差 |',
          '|---:|---|---|---|---|---:|---:|']
    def cell(q):
        text=opt.label(q['shape'])+' ('+q['match']+')' if q['shape'] else '未交'
        return f"[{text}](live/{q['id']}.md)"
    for b in draw.GROUPS:
        txt=' | '.join(cell(d[w.key(b,'F',a)]) for a in 'ABXY')
        z=effects[b,'F']
        out.append(f"| {b} | {txt} | {signed(z['net'])} | {signed(z['advantage'])} |")
    out+=['','## 把共同的索引接回去','',
          '将两份实际动作放到 A、B 表上。原配的总件数减去互换后总件数，正表示原配更好。对 X、Y 仍按 A、B 计，任何完全相同的指派都必得零。另列两人的指派是否逐项相同。此处允许知道哪一类对应哪一行，信息多于无名形状。','',
          '| 组 | F 原配优势 | F 打乱后 | F 差 | C 原配优势 | C 打乱后 | C 差 | F 同指派 AB / XY | C 同指派 AB / XY |',
          '|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for b in draw.GROUPS:
        vals=[]
        same=[]
        for m in 'FC':
            two=[by[b,m,k] for k in ('AB','XY')]
            vals.extend([signed(q['indexed']) for q in two]+[signed(effects[b,m]['indexed'])])
            same.append(counts([{True:'是',False:'否',None:'—'}[z['same_indexed_action']] for z in two]))
        out.append('| '+str(b)+' | '+' | '.join(vals+same)+' |')
    out+=['','## 每份动作的收益和反例','',
          '实际为当时的件数，最高为同一张表的精确上限。A 与 B 为将同一份指派带着索引搬到两表的件数，收入差按各自隐藏来源减另一侧。距 A 与距 B 只用无名形状。拒绝指未被入口接受的操作。未交的跨表项留空。','',
          '| 访问 | 实际 / 最高 | 试算 / 拒绝 | A | B | 收入差 | 距 A | 距 B |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for b in draw.GROUPS:
        for m in 'FC':
            for a in 'ABXY':
                z=d[w.key(b,m,a)]
                src=f"[{z['id']}](live/{z['id']}.md)"
                vals=[str(z['scores'][k]) for k in 'AB']+[signed(z['gap'])]+[str(z['distances'][k]) for k in 'AB'] if z['scores'] else ['—']*5
                out.append(f"| {src} | {z['score']} / {z['top']} | {z['trials']} / {z['rejected']} | "+' | '.join(vals)+' |')
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    h=pages.replay(strict=False)
    verify.audit(h,strict=False)
    data=analyze(h)
    print(dump({k:s for k,s in data['stats'].items() if k.startswith('all')}))
    if '--partial' not in sys.argv:
        require(len(h)==w.MAX and len(data['pairs'])==40 and len(data['effects'])==20,'incomplete')
        opt.write_files({'results.json':dump(data)+'\n','RESULTS.md':note(data)},'--write' in sys.argv)
