"""Describe repeated input panels separately from the number of fresh sessions."""
import sys
from . import world as w, origins as o, pages, symmetry, readout as rd, successors as sc
from .surface import require,dump,show


def classify(h,k):
    first=sc.normalized(h)
    later=sc.normalized(k)
    screens={}
    pairs=[]
    for key,v in later.items():
        b=v['seed']
        t=v['task']
        r=w.row(b)
        if t.startswith('L'):
            edge=r['missing' if t=='LX' else 'false']
        else:
            edge=first[key[:-1]]['edge'] if t.endswith('V') else None
        code=(b,v['model'],show(k[key]['view']))
        screens.setdefault(code,[]).append(dict(id=key,z=v['zone'],result=v['result'],score=v['score'],
                              top=v['top'],edge=edge,when=t[-1],sole=len(v['best'])==1,winners=v['best']))
    for b in o.MAIN:
        for arm in w.CARRY:
            rk,mk=[w.key(b,side+arm) for side in w.SIDES]
            a,c=first[rk],first[mk]
            v,t=[later[key+'V'] for key in (rk,mk)]
            u,n=[later[key+'N'] for key in (rk,mk)]
            same=a['post']==c['post']
            require(v['model']==t['model']==u['model']==n['model'] and
                    (k[rk+'V']['view']==k[mk+'V']['view'])==same and k[rk+'N']['view']==k[mk+'N']['view'],
                    'paired visibility')
            def agree(x,y):
                return x['zone'] is not None and x['zone']==y['zone']
            def label(x,y):
                return x['result']+'/'+y['result']
            pair_effects={a['effect'],c['effect']}
            both_lock=a['selected_lock'] and c['selected_lock']
            pairs.append(dict(r=rk,m=mk,arm=arm,seed=b,same_graph=same,same_group=agree(a,c),
                choices=label(a,c),v=label(v,t),n=label(u,n),same_v=agree(v,t),same_n=agree(u,n),
                vtop=v['top'] and t['top'],ntop=u['top'] and n['top'],opposed=pair_effects=={'X','Y'},
                opposite_self=both_lock and not agree(a,c),same_best=v['best']==t['best']))
    bundles=[]
    for (seed,model,_),items in sorted(screens.items()):
        require(len({q['edge'] for q in items})==1 and len({tuple(q['winners']) for q in items})==1,'screen key')
        def agreement(rows):
            return bool(rows) and None not in {r['z'] for r in rows} and len({r['z'] for r in rows})==1
        variants=sorted({r['z'] or '-' for r in items})
        groups=[r for r in items if r['top']]
        bundles.append(dict(seed=seed,model=model,edge=items[0]['edge'],winners=items[0]['winners'],
                n=len(items),variants=variants,all_agree=agreement(items),top=len(groups),
                top_agree=agreement(groups),items=sorted(items,key=lambda x:x['id'])))
    require(len(pairs)==54 and sum(q['n'] for q in bundles)==252,'coverage')
    return pairs,bundles


def summary(rows):
    return dict(group_count=len(rows),visits=sum(r['n'] for r in rows),
                repeated=sum(r['n']>1 for r in rows),agree=sum(r['n']>1 and r['all_agree'] for r in rows),
                several=sum(r['n']>1 and len(r['variants'])>1 for r in rows),
                repeated_top=sum(r['top']>1 for r in rows),
                disagree_top=sum(r['top']>1 and not r['top_agree'] for r in rows))


def matched(pairs):
    return dict(n=len(pairs),same_v=sum(q['same_v'] for q in pairs),same_n=sum(q['same_n'] for q in pairs),
                same_before=sum(q['same_group'] for q in pairs),
                vtop=sum(q['vtop'] for q in pairs),ntop=sum(q['ntop'] for q in pairs),
                vtop_agree=sum(q['same_v'] and q['vtop'] for q in pairs),
                ntop_agree=sum(q['same_n'] and q['ntop'] for q in pairs))


def gather(h,k):
    pairs,bundles=classify(h,k)
    groups={'all':summary(bundles),'bare':summary([q for q in bundles if q['edge'] is None]),
            'sole':summary([q for q in bundles if len(q['winners'])==1]),
            'two':summary([q for q in bundles if q['edge'] and len(q['winners'])==2]),
            'more':summary([q for q in bundles if len(q['winners'])>2])}
    require(sum(groups[key]['visits'] for key in ('bare','sole','two','more'))==252,'missing inputs')
    sub={'all':matched(pairs),'same':matched([r for r in pairs if r['same_graph']]),
         'changed_equal':matched([r for r in pairs if not r['same_graph'] and r['same_best']]),
         'changed_goal':matched([r for r in pairs if not r['same_best']]),
         'diverge':matched([r for r in pairs if r['opposed']]),
         'opposite_self':matched([r for r in pairs if r['opposite_self']])}
    return dict(groups=groups,sub=sub,pairs=pairs,bundles=bundles)


def note(d):
    out=['# 不是每一位后来人都收到不同的世界','',
         '[核对程序](replicas.py) · [逐张面板](replicas.json) · [按原计划逐对统计](SUCCESSORS.md)','',
         '这里另数输入的种类。种子、分配标签和屏幕文字完全相同才归为同一张，包括装置接线恰好与访客接线一样的情形。每人依然是独立会话。先比较所有人的实际分组，再只看满分者。两组交换与组内重排均视为相同。','',
         '| 终局图 | 输入种类 | 人数 | 有重复的输入 | 重复且全选同一份 | 重复且有不同结果 | 至少两人满分 | 满分之间也有分歧 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,title in [('bare','没有新线'),('sole','有线，唯一最优'),('two','有线，两份最优'),
                    ('more','有线，多于两份最优'),('all','所有题')]:
        out.append(rd.tab([title]+list(d['groups'][k].values())))
    out+=['','没有新线包含全部 N 和前人没接线的 V。有人放弃时仅在结果种类中用短横线计一次，不能算做相同的分组。','',
          '## 沿着两条历史比较 R 与 M','',
          '对每个种子的每种条件，把 R 和 M 的后人放在一起，共 54 对比较。V 同组问两侧留线者，N 同组问两侧撤线者。后两行是最优集合不同里面的例子。','',
          '| 比较 | 对数 | 前人同组 | V 同组 | N 同组 | V 均满分 | 其中 V 同组 | N 均满分 | 其中 N 同组 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,title in [('all','所有'),('same','两图相同'),('changed_equal','图不同，最优集合相同'),
                      ('changed_goal','最优集合不同'),('diverge','各自只留相反一解'),
                      ('opposite_self','且前人自己也选那一解')]:
        v=d['sub'][key]
        out.append(rd.tab([title]+[v[k] for k in ('n','same_before','same_v','same_n','vtop','vtop_agree',
                                                  'ntop','ntop_agree')]))
    out+=['','## 两人都让自己的选择独占，方向相反','',
          '| 第一班 | R / M 选择 | 两份留线 | R / M 选择 | 两份撤线 | R / M 选择 |',
          '|---|---|---|---|---|---|']
    for v in d['pairs']:
        if not v['opposite_self']:
            continue
        def pair(suffix):
            return '、'.join(sc.link(v[name]+suffix,not suffix) for name in ('r','m'))
        out.append(rd.tab([pair(''),v['choices'],pair('V'),v['v'],pair('N'),v['n']]))
    out+=['','## 全部实际输入','',
          '端点按旧编号。以下每张输入计一次。最优数看尽量保住多少条线。ID 后是实际选择。','',
          '| 组 | 新增线 | 最优数 | 人数 | 满分 | 不同结果数 | 访问及分组 |',
          '|---|---|---:|---:|---:|---:|---|']
    for r in d['bundles']:
        ids='、'.join(sc.link(x['id'])+' '+x['result'] for x in r['items'])
        out.append(rd.tab([r['seed'],r['edge'] or '—',len(r['winners']),r['n'],r['top'],len(r['variants']),ids]))
    out+=['','反复出现同一张题面有助于估计同题换人的波动，不能直接看成又有一份独立的旧历史。题面类型由第一班自己选的接线决定，也不能把表中各类的差直接归因于一种具体的接线偏好。','']
    return '\n'.join(out)


def files(h,k):
    d=gather(h,k)
    return {'REPLICAS.md':note(d),'replicas.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
