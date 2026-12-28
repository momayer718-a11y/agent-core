"""Labelled diagnostics, name-free reassignment and matched-pay alternatives."""
from collections import Counter
import sys

from . import graphs as g, oracle as o, pages, verify, surface, world as w
from .rules import maximum
from .surface import require, dump

TREE = '05.15.26.36.47.57.67'
RING = '16.27.34.36.47.56.57'
ORDER = '+=-'


def sign(x):
    return '+' if x>0 else '-' if x<0 else '='


def tab(values):
    counts = Counter(sign(q) for q in values)
    return [counts[q] for q in ORDER]


def fmt(values):
    return ' / '.join(map(str,values))


def one(t):
    c=t['case']
    b,r,a = (c[k] for k in ('block','seed','arm'))
    p = w.exposure(b,r)
    net = g.parse(t['answer']['picks'],p['names']['net'])
    src,tgt = [p[k] for k in (('old','broad') if a=='A' else ('broad','old'))]
    here,other = o.details(b,r,a)
    current = o.score(net,src)
    cross = o.score(net,tgt)
    kind = o.tag(net)
    preferred,other_best = o.ceiling(here,kind),o.ceiling(other,kind)
    require(current==t['answer']['score'] and current<=preferred and cross<=other_best,
            'inconsistent score')
    if net:
        s = o.spectrum(b,r,a,current)
        require(kind in s['types'],'missing chosen form')
        same = s['counts']
        forms = len(s['types'])
        tree_n = here[TREE].get(str(current),[0])[0]
        alternatives = {}
        for direction,mask in s['examples'].items():
            trial = o.unpack(mask)
            expr=' '.join(g.display(trial,p['names']['net']))
            other_tag=o.tag(trial)
            diff=o.ceiling(here,other_tag)-o.ceiling(other,other_tag)
            require(sign(diff)==direction and surface.evaluate(t['view'],expr)['score']==current,
                    'alternative infeasible')
            alternatives[direction]=dict(expr=expr,delta=diff,type=other_tag)
    else:
        same={q:0 for q in ORDER}
        forms,tree_n,alternatives=0,0,{}
    return dict(id=c['id'],seq=t['info']['seq'],b=b,r=r,a=a,model=c['model'],kind=kind,
                expr=t['info']['end'],original=current,kept_cross=cross,kept=current-cross,
                home=preferred,away=other_best,free=preferred-other_best,
                optimum=maximum(here),other_opt=maximum(other),equal=maximum(here)==maximum(other),
                same=same,forms=forms,tree=tree_n,alternatives=alternatives)


def measures(rows):
    valid=[v for v in rows if v['kind']!='-']
    count=Counter(v['kind'] for v in valid)
    n=len(valid)
    return dict(n=n,passes=len(rows)-n,paid_max=sum(v['original']==v['optimum'] for v in valid),
            labels=tab(v['kept'] for v in valid),anon=tab(v['free'] for v in valid),
            distinct=len(count),most=count.most_common(3),
            tree=count[TREE],ring=count[RING],multiple=sum(v['forms']>1 for v in valid),
            expected_tree=sum(v['tree']/sum(v['same'].values()) for v in valid),
            expected_ring=sum(o.details(v['b'],v['r'],v['a'])[0][RING].get(str(v['original']),[0])[0]/
                             sum(v['same'].values()) for v in valid),
            strict_forced=sum(v['same']['=']+v['same']['-']==0 for v in valid),
            strict_reverse=sum(v['free']>0 and v['same']['-']>0 for v in valid),
            sign_forced=sum(sum(n>0 for n in v['same'].values())==1 for v in valid),
            both_possible=sum(v['same']['+']>0 and v['same']['-']>0 for v in valid))


def pairs(rows):
    table={v['id']:v for v in rows}
    out=[]
    for b,r in w.PAIRS:
        q,l=[table.get(w.key(b,r,'N',a)) for a in 'AB']
        if q is None or l is None:
            continue
        total = q['free']+l['free']
        is_same = q['kind']==l['kind']
        require(not is_same or total==0,'same object different predicted origin')
        out.append(dict(b=b,r=r,equal=q['equal'],A=q['id'],B=l['id'],same=is_same,
                        gaps=[q['free'],l['free']],both=min(q['free'],l['free'])>0,
                        reverse=max(q['free'],l['free'])<0,
                        mean=total/2,kept=(q['kept']+l['kept'])/2,
                        compete=sign(total)))
    return out


def summarize(pr):
    return dict(n=len(pr),same=sum(v['same'] for v in pr),strict=sum(v['both'] for v in pr),
                reverse=sum(v['reverse'] for v in pr),assignment=tab(v['mean'] for v in pr),
                named=tab(v['kept'] for v in pr),benefit=sum(v['mean'] for v in pr)/len(pr) if pr else None)


def analyze(h):
    rows = sorted((one(t) for t in h.values() if t['case']['task']=='N'),key=lambda v:v['seq'])
    pr = pairs(rows)
    return dict(items=rows,pairs=pr,groups={name:measures(group) for name,group in [
        ('all',rows),('A',[t for t in rows if t['a']=='A']),('B',[t for t in rows if t['a']=='B']),
        ('equal',[t for t in rows if t['equal']]),('unequal',[t for t in rows if not t['equal']]),
        ('early',rows[:25]),('late',rows[25:])]},
        summary={name:summarize(group) for name,group in [('all',pr),('equal',[u for u in pr if u['equal']]),
        ('unequal',[u for u in pr if not u['equal']])]})


def write_files(files,write):
    for name,doc in files.items():
        path=w.HERE/name
        if write:
            path.write_text(doc)
        else:
            require(path.read_text()==doc,'report drift '+name)


def link(k):
    return f'[{k}](live/{k}.md)'


def report(data):
    p=data['summary']['all']
    vals=data['groups']
    a=vals['all']
    lines=['# 只凭新造的东西，还能分回来源吗','',
           '[事前方案](PLAN.md) · [全部可行形状](RULES.md) · [同分替代](ALTERNATIVES.md) · [逐件数据](routes.json)','',
           f"48 人里有 {a['paid_max']} 人拿到各自最高分，留下 {a['distinct']} 种不同形状。"
           f"去掉名字后，有 {p['same']} 对完全相同，有 {p['strict']} 对两边都在自己的来源上严格占优。"
           '下面的分数由观察者穷举安装。下一个人选择了哪批机器，需要另读实际来访记录。','',
           '## 换名丢掉多少','',
           '“保留对应”用观察者知道的原站名，同时在两批需求上测试实际安装。“去名”分别允许两个候选获得最佳安装，只问实物本身能做什么。前者不属于下一位掌握的信息。每组依次为来源占优 / 平 / 对方占优。','',
           '| 分组 | 完成 | 满分 | 保留对应 | 去名 |','|---|---:|---:|---|---|']
    for k,title in [('all','全部'),('A','A 原图'),('B','B 重接'),('equal','上限相同'),('unequal','上限不同')]:
        u=vals[k]
        lines.append(f"| {title} | {u['n']} | {u['paid_max']} | {fmt(u['labels'])} | {fmt(u['anon'])} |")
    lines+=['','## 先把两件放在一起，再问能不能配成一对','',
            '把两件实物各放回来源的总分，与交换后总分比较。这里每一侧只能放一件。只要一件特别适合自己的来源，即使另一件打平，也可能配对成功。因此另列两件各自都偏向来源的严格标准。','',
            '| 分组 | 对数 | 同形 | 两件均严格偏自己 | 两件均偏错 | 整对分回 / 平 / 反 | 每件平均分差 |',
            '|---|---:|---:|---:|---:|---|---:|']
    for k,title in [('all','全部'),('equal','上限相同'),('unequal','上限不同')]:
        u=data['summary'][k]
        lines.append(f"| {title} | {u['n']} | {u['same']} | {u['strict']} | {u['reverse']} | {fmt(u['assignment'])} | {u['benefit']:.2f} |")
    lines+=['','## 二十四对原始记录','',
            '同形指在任意换名下可完全重合。每件分差是自己那批的最高分减另一批的最高分。最右是两件合起来的比较，+ 代表按出处匹配更好。','',
            '| A | B | 两批上限 | 同形 | A 分差 | B 分差 | 整对 |',
            '|---|---|---|---|---:|---:|---|']
    by={v['id']:v for v in data['items']}
    for q in data['pairs']:
        u,v=[by[q[a]] for a in 'AB']
        lines.append(f"| {link(u['id'])} | {link(v['id'])} | {u['optimum']}、{v['optimum']} | "
                     f"{'是' if q['same'] else '否'} | {u['free']:+} | {v['free']:+} | {q['compete']} |")
    lines+=['','## 另一种共同形状','',
            '看完前 25 件后，另列之后 23 件。前半段提示了一棵树，三处各连三条，五处各连一条。还列一个五边形带两个短枝和一个孤立点的形状。若 28 对都有需求，它们都是总分最高的三种形状之一。','',
            '从每张盘所有与真人同分的合法安装里均匀抽取，按该形状所占比例相加，得到“同分期望”。这项参照不代表模型在随机选，也不代表按无名形状均匀选。','',
            '| 分段 | 件数 | 树实见 | 同分期望 | 五边形实见 | 同分期望 |',
            '|---|---:|---:|---:|---:|---:|']
    for k,title in [('early','前 25'),('late','后 23'),('all','全部')]:
        v=vals[k]
        lines.append(f"| {title} | {v['n']} | {v['tree']} | {v['expected_tree']:.2f} | {v['ring']} | {v['expected_ring']:.2f} |")
    lines+=['',f"在全部 {o.space()['total']:,} 个有名可行安装中，树有 {o.space()['classes'][TREE]:,} 个，五边形这种接法有 {o.space()['classes'][RING]:,} 个。"
            '同一形状跨地块再现，也可能是共同的容量和计分条件所致，不能单靠重复证明两个来访者传递过信息。','']
    return '\n'.join(lines)


def alternatives(data):
    a=data['groups']['all']
    lines=['# 不改现场分数，有没有另一种来历','',
           '所有替代都只在观察端枚举，再把表达式送入同一计分函数核验。没有替换任何实际作答。表中先列真人分数、原作品的匿名分差，再列同分安装中不同匿名形状数，以及其中归自己 / 平 / 归另一批的安装数。最后一栏优先列一个与实际方向相反的替代，若没有，才列能改变平局状态的替代。','',
           f"在 {a['n']} 件里，{a['multiple']} 件存在同分异形的选项。{a['strict_forced']} 件只要拿到这个分数就会严格偏向自己的来源。"
           f"{a['strict_reverse']} 件实际偏自己，同时有同分、严格偏向另一侧的替代。"
           '等分可替代只证明当前报酬不能唯一决定行为，未证明意图。','',
           '| 访问 | 分 | 分差 | 形状 | 同分安装 | 另一种同分安装及匿名分差 |',
           '|---|---:|---:|---:|---|---|']
    for v in data['items']:
        d=v['free']
        select='-=' if d>0 else '+=' if d<0 else '+-'
        opts=v['alternatives']
        q=next((opts[sign] for sign in select if sign in opts),None)
        spec = f"`{q['expr']}` {q['delta']:+}" if q else '无'
        lines.append(f"| {link(v['id'])} | {v['original']} | {d:+} | {v['forms']} | "
                     f"{fmt([v['same'][s] for s in ORDER])} | {spec} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    h=pages.replay(strict=False)
    verify.audit(h,strict=False)
    data=analyze(h)
    print(dump(data['groups']['all']))
    print(dump(data['summary']))
    if '--partial' not in sys.argv:
        require(len(data['items'])==48,'not done')
        write_files({'ROUTES.md':report(data),'ALTERNATIVES.md':alternatives(data),
                     'routes.json':dump(data)+'\n'},'--write' in sys.argv)
