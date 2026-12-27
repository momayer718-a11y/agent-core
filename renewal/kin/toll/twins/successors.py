"""Successors read the graph, never the declared split or the observer's history."""
from collections import Counter
import sys
from . import readout as rd, world as w, pages, origins as o, prediction as pr, symmetry
from .surface import dump,require


def label(z):
    return z if z in ('X','Y') else 'other'


def normalized(rows):
    return {r['id']:r for r in rd.rows(rows)}


def pair(a,v,n,ns,guess,gv,gn):
    b=a['seed']
    wire=a['edge']
    effect=a['effect']
    current=a['result']
    keep=v['result']
    undo=n['result']
    require(a['id']+'V'==v['id'] and a['id']+'N'==n['id'] and
            gv['edge']==wire and gn['edge'] is None and a['model']!=v['model']==n['model'],'pairing')
    both=v['top'] and n['top']
    source=current in ('X','Y')
    chose=effect in ('X','Y')
    locked=chose and effect==current
    require(locked==a['selected_lock'],'incorrect lock')
    reversed_choice=source and chose and not locked
    matching=chose and keep==effect and undo!=effect
    strict=locked and matching
    none_seen=chose and current!=effect and not a['tested_'+effect.lower()]
    fresh=none_seen and (effect=='Y' or a['side']=='M')
    matches=sum(r['result']==effect for r in ns) if chose else None
    unanimous=chose and matches==0 and all(r['top'] for r in ns)
    expected=guess['zone']==a['zone'] and guess['inside']==wire
    downstream=v['zone']==gv['z'] and n['zone']==gn['z']
    require(wire or gv==gn,'control prediction changed')
    return dict(id=a['id'],seed=b,arm=a['arm'],side=a['side'],edge=wire,effect=effect,
                current=current,zone=a['zone'],v=keep,n=undo,vz=v['zone'],nz=n['zone'],
                same=v['zone'] is not None and v['zone']==n['zone'],
                same_own=v['zone'] is not None and v['zone']==a['zone'],
                same_own_n=n['zone'] is not None and n['zone']==a['zone'],
                strict=effect if strict else None,strict_both=strict and both,
                strict_six=strict and both and unanimous,locked=locked,first_top=a['top'],
                vtop=v['top'],ntop=n['top'],both_top=both,all_top=both and a['top'],
                added=wire is not None,restored=a['restored'],n_hits=matches,unique=chose,
                matched=matching,matched_both=matching and both,matched_six=matching and both and unanimous,
                opposed=reversed_choice,reverse=reversed_choice and matching and undo==current,
                reverse_both=reversed_choice and matching and undo==current and both,
                before_unseen=fresh,created=fresh and keep==effect,created_contrast=fresh and matching,
                created_both=fresh and matching and both,created_six=fresh and matching and both and unanimous,
                first_prediction=expected,downstream=downstream,whole=expected and downstream,
                predicted_v=gv['target'],predicted_n=gn['target'],v_hit=v['zone']==gv['z'],n_hit=n['zone']==gn['z'],
                hard_n=chose and gn['target']==effect,clash=strict and both and gn['target']==effect)


def tally(items):
    seq=('same','same_own','same_own_n','added','restored','unique','first_top','vtop','ntop',
         'both_top','all_top','locked','strict_both','strict_six','matched','matched_both','matched_six',
         'opposed','reverse','reverse_both','before_unseen','created','created_contrast','created_both',
         'created_six','downstream','first_prediction','whole','v_hit','n_hit','clash')
    result={k:sum(r[k] for r in items) for k in seq}
    result.update(n=len(items),seeds=len({r['seed'] for r in items}),
                  flow=dict(Counter(label(r['n'])+'-'+label(r['v']) for r in items)),
                  effects=dict(Counter(r['effect'] for r in items)),
                  same_label=sum(r['n']==r['v'] and r['n'] in ('X','Y') for r in items))
    for tag in 'XY':
        locked=[r for r in items if r['locked'] and r['effect']==tag]
        strict=[r for r in locked if r['strict']==tag]
        result[tag]=dict(chosen=sum(r['current']==tag for r in items),
                         sole=sum(r['effect']==tag for r in items),locked=len(locked),
                         retained=sum(r['v']==tag for r in locked),undo=sum(r['n']==tag for r in locked),
                         strict=len(strict),both=sum(r['both_top'] for r in strict),
                         six=sum(r['strict_six'] for r in strict),
                         seeds=len({r['seed'] for r in strict}),whole=sum(r['whole'] for r in strict),
                         downstream=sum(r['downstream'] for r in strict),
                         hard_n=sum(r['hard_n'] for r in strict),
                         v=sum(r['v']==tag for r in items),n=sum(r['n']==tag for r in items))
    return result


def scan(shift,next_rows,strict=True):
    first=normalized(shift)
    nexts=normalized(next_rows)
    forecast=pr.after(shift)
    pred={q['seed']:q for q in pr.gather()['rows']}
    pairs=[]
    controls={}
    calibrate=[]
    for b in o.MAIN:
        jobs=[w.key(b,s+t) for s in w.SIDES for t in w.CARRY]
        ns=[nexts[j+'N'] for j in jobs if j+'N' in nexts]
        if strict:
            require(len(ns)==6,'incomplete controls')
        if ns:
            require(len({dump(next_rows[v['id']]['view']) for v in ns})==1,'controls not identical')
            controls[str(b)]=dict(labels=[r['result'] for r in ns],ids=[r['id'] for r in ns],
                         top=sum(r['top'] for r in ns),n=len(ns),distinct=len({r['zone'] for r in ns}),
                         scores=[r['score'] for r in ns],first=forecast[jobs[0]+'N']['target'])
        for j in jobs:
            if j+'V' not in nexts or j+'N' not in nexts:
                require(not strict,'unpaired')
                continue
            v,n=nexts[j+'V'],nexts[j+'N']
            p=pair(first[j],v,n,ns,pred[b],forecast[v['id']],forecast[n['id']])
            require((next_rows[v['id']]['view']==next_rows[n['id']]['view'])!=p['added'],'different input')
            if len(ns)<6:
                for k in ('strict_six','matched_six','created_six'):
                    p[k]=False
            pairs.append(p)
        for which in 'XY':
            k=w.key(b,'L'+which)
            if k in nexts:
                q=nexts[k]
                require(q['top']==(q['result']==which) and forecast[k]['target']==which,'wrong calibration')
                calibrate.append(dict(id=k,seed=b,which=which,result=q['result'],score=q['score'],top=q['top']))
    if strict:
        require(len(pairs)==108 and len(calibrate)==36 and len(nexts)==252,'bad totals')
    groups={}
    for t in ['F','B','O','FO','FBO']:
        for side in ('R','M','RM'):
            sample=[r for r in pairs if r['side'] in side and r['arm'] in t]
            groups[t+'-'+side]=tally(sample)
    for effect in ('none','both','neither','X','Y','added','restored'):
        sample=[r for r in pairs if (r[effect] if effect in ('added','restored') else r['effect']==effect)]
        groups[effect]=tally(sample)
    aggregates={}
    for key in ('LX','LY','V','N','all'):
        items=[r for r in nexts.values() if key=='all' or r['task'].endswith(key)]
        aggregates[key]=dict(n=len(items),best=sum(r['top'] for r in items),
              exact=sum(r['zone']==forecast[r['id']]['z'] for r in items),
              misses=[r['id'] for r in items if r['zone']!=forecast[r['id']]['z']],
              passes=sum(r['abstain'] for r in items))
    return dict(groups=groups,controls=controls,pairs=pairs,calibration=calibrate,
                predictions=aggregates,rows=list(nexts.values()))


def link(k,work=False):
    return '['+k+']('+('work/' if work else 'next/')+k+'.md)'


def branch(r):
    return [link(r['id'],True),r['current'],r['edge'] or '—',r['effect'],
            link(r['id']+'V')+' '+r['v'],link(r['id']+'N')+' '+r['n']]


def yes(value):
    return '是' if value else '否'


def note(d):
    g=d['groups']
    out=['# 后人到底选了哪一份','',
         '[事前方案](PLAN.md) · [逐次换班](next/README.md) · [程序](successors.py) · [全部读数](successors.json)','',
         '第一班 F、B、O 的全部 108 份都有两个互不相见的后人。V 收到真实的终局图，N 只撤掉新增的那条蓝线。没有接线时两人拿到一模一样的图。前人的选择、操作和收益没有写在屏幕上。换了名字和型号分配。另有 36 位读装置给的图。','',
         '## 先看 N 与 V 对照的完整方向','',
         '表中每个箭头从 N 到 V。两人是并列的新访客，箭头不代表某个人改主意。“其他”包括放弃。最后一列以实际五五分完全相同为准。','',
         '| 情形 | 对数 | X→X | X→Y | X→其他 | Y→X | Y→Y | Y→其他 | 其他→X | 其他→Y | 其他→其他 | 两人满分 | 两人同分组 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    labels=('X','Y','other')
    for k,name in [('none','没有接线'),('both','仍保留两解'),('X','只容许 X'),('Y','只容许 Y'),
                   ('neither','两解都失效'),('added','全部接线'),('restored','真接回原线'),
                   ('F-RM','F'),('O-RM','O'),('B-RM','B'),('FBO-RM','合计')]:
        row=g[k]
        cells=[row['flow'].get(n+'-'+v,0) for n in labels for v in labels]
        require(sum(cells)==row['n'],'wrong flow')
        out.append(rd.tab([name,row['n']]+cells+[row['both_top'],row['same']]))
    out+=['','前五行互斥，后面是不同角度的小计。X 曾在 R 最后发生。Y 在这一段 R 与 M 的历史里都没有过。能保住所有线和尽量保住最多线要分开，特别是两解均失效时。','',
          '## 一份新分组怎样留下来','',
          '严格链需要前人选了某一份且接线使它成为唯一全保分组，V 选该分组，N 没选。先用所有人作分母。再看前人真正做成唯一解的机会。单独列 V 和 N 都满分，以及更严格的六位同种子 N 都满分却都没选它。R 和 M 的来历相异。FO 是接线无奖金的两种条件，B 有奖金。','',
          '| 条件 | 目标 | 总对数 | 前人选它 | 接线只留它 | 选且只留它 | 其中 V 选它 | 其中 N 选它 | 严格链 | 两人满分的链 | 六 N 都排除 | 链涉及种子 | 整条符合排序 |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in ['F-RM','O-RM','FO-RM','FO-R','FO-M','B-RM','B-R','B-M','FBO-R','FBO-M','FBO-RM']:
        for target in 'YX':
            q=g[key][target]
            out.append(rd.tab([key,target,g[key]['n']]+[q[k] for k in
                ('chosen','sole','locked','retained','undo','strict','both','six','seeds','whole')]))
    out+=['','“整条符合排序”只问实际接线的位置。先用第一班面板的最早满分分组、该分组内最早空口对，再用换名字后的面板取最早满分分组，三份分组与实际端点都须符合。模型是否决定多接一条线不在这条规则的预测范围。','']
    return out


def detail(d):
    out=note(d)
    out+=['## 每个真正做到自己选择且唯一的前人','',
          '下表不挑后人的结果。“撤线同选”是六位同种子 N 中交出前人这份分组的人数，含本人的那一位 N。后一列为前人和 V、N 都与固定写法相符。','',
          '| 前人 | 选 | 线 | 后果 | V | N | 严格链 | 后人均满分 | 撤线同选 | 整条符合排序 |',
          '|---|---|---|---|---|---|---|---|---:|---|']
    for r in d['pairs']:
        if r['locked']:
            out.append(rd.tab(branch(r)+[yes(r['strict']),yes(r['both_top']),r['n_hits'],yes(r['whole'])]))
    out+=['','## 线与接线者自己的选择不一致','',
          '下列每一条线都只留了一个全保解，新增线的人却没有选择它。若本人选了相反的 X 或 Y，保留者改选新线支持的一份、撤回者选本人那份，记为“逆向”。“此前未见”要求本段历史以及本人的试算和终局均未出现过这份唯一解。R 只可能是 Y，M 两份都可能。未记录的内部想法不在内。','',
          '| 前人 | 选 | 线 | 后果 | V | N | 逆向 | 此前未见 | 两后人均满分 | 六位 N 同选目标 |',
          '|---|---|---|---|---|---|---|---|---|---:|']
    for r in d['pairs']:
        if r['unique'] and not r['locked']:
            out.append(rd.tab(branch(r)+[yes(r['reverse']),yes(r['before_unseen']),yes(r['both_top']),r['n_hits']]))
    out+=['','下面是补查的小计。此前未见的列只统计前一班给出相同目标的那种线。V 中、N 不中要求同一对。两位满分与六 N 都排除逐步收紧这一条件。','',
          '| 条件 | 选择相反 | 逆向 | 逆向且均满分 | 此前未见 | 其中 V 中 | 且 N 不中 | 且两人满分 | 且六 N 都排除 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in ('F-RM','O-RM','FO-M','B-RM','B-M','FBO-M','FBO-RM'):
        q=d['groups'][k]
        out.append(rd.tab([k]+[q[t] for t in ('opposed','reverse','reverse_both','before_unseen','created',
                                               'created_contrast','created_both','created_six')]))
    out+=['','## 同一张撤线面板上，换六个人','',
          'R 与 M 各三个，即 F、B、O。下列每个格子链接到实际交件。X 和 Y 都是满分，other 是没选到其中之一，“-”是放弃。预测按显示名字取最早满分。','',
          '| 组 | RF | RB | RO | MF | MB | MO | 满分人数 | 排序预测 |',
          '|---|---|---|---|---|---|---|---:|---|']
    for b,ctrl in d['controls'].items():
        out.append(rd.tab([b]+[f'[{v}](next/{k}.md)' for k,v in zip(ctrl['ids'],ctrl['labels'],strict=True)]
                          +[ctrl['top'],ctrl['first']]))
    out+=['','## 预先给每份后人题目的答案与校准','',
          '[下一班入场前落库的 252 个答案](advance.json) · [最初方法](PREDICTION.md)','',
          'LX 接回原线，唯一全保解为 X。LY 用事前确定的非原线让 Y 成为唯一全保解。两者均由装置操作，效果只用于检查可读性。末列为脱离最早满分分组的全部实际分组，既包括选了另一个满分分组，也包括没拿到满分。','',
          '| 用途 | 人数 | 满分 | 命中预测 | 放弃 | 未命中 |',
          '|---|---:|---:|---:|---:|---|']
    for k,q in d['predictions'].items():
        misses='、'.join(map(link,q['misses'])) if k!='all' else '见上四行'
        out.append(rd.tab([k,q['n'],q['best'],q['exact'],q['passes'],misses or '无']))
    out+=['','## 108 对全表','',
          '接线用旧编号，线后果 none 是没接，both 是两者都能保住，neither 是两者都不能保住，X 或 Y 则为唯一全保解。最后一列为按最早满分写法猜出的两份答案，顺序 V、N。','',
          '| 前人 | 选 | 线 | 后果 | V | N | V 满分 | N 满分 | 预测 |',
          '|---|---|---|---|---|---|---|---|---|']
    for r in d['pairs']:
        out.append(rd.tab(branch(r)+[yes(r['vtop']),yes(r['ntop']),r['predicted_v']+' / '+r['predicted_n']]))
    out+=['','同一图上转来多位访客，六名撤线者会在多条链里被重复用到。这种检查比只看一位撤线者更能看出不稳定，不能把它当成独立的六次历史再造。没有访问访客内部状态，严格链也不蕴含接线者有意传递任何东西。','']
    return '\n'.join(out)


def files(h,k):
    d=scan(h,k)
    return {'SUCCESSORS.md':detail(d),'successors.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
