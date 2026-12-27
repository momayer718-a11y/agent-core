"""Actual second-generation recoveries, matched counterfactuals and same-panel disagreement."""
from collections import Counter
import sys
from . import world as w, pages, first as f, theory as th, readout as ro
from .surface import require,dump


def read(h1,h2):
    data={k:f.describe(k,r) for k,r in sorted(h1.items())}
    allrows=[]
    links=w.handover(2,h1)
    for k,r in sorted(h2.items()):
        b=r['case']['seed']
        code=r['case']['task']
        if code[0]!='Z':
            parent=data[k]['z']
            a=code[1]
        else:
            parent=None
            a=code[1] if code in ('ZA','ZB') else None
        row=ro.describe(k,r,parent,a)
        require(row['letters']==links[k],'altered handoff')
        if code[0]!='Z':
            src=data[k]
            require(row['edges']==src['edges'] and row['tests']['target']['fits']==src['compatible'],
                    'bad record linkage')
            row.update(from_local=src['local'],from_hit=src['same'])
        allrows.append(row)
    return data,allrows


def compare(prior,rows):
    d={q['id']:q for q in rows}
    contrasts=[]
    for k,y in d.items():
        if y['t'][0]=='Z':
            continue
        x=prior[k]
        b,t,a=x['b'],x['t'],x['a']
        alt='ZH' if t in 'OKEP' else 'ZX'
        ctl=w.key(b,alt)
        alt2=ctl if alt=='ZH' else w.key(b,'ZY')
        if ctl not in d or alt2 not in d:
            continue
        c=d[ctl]
        c2=d[alt2]
        own=y['tests'][a]
        base=c['tests'][a]
        require(own==y['tests']['target'] and base['supported']==x['H' if alt=='ZH' else 'X'],
                'alternate does not have the prescribed contacts')
        paid=x['paid_group'] or x['paid_press']
        permitted=own['fits'] and not base['fits']
        opportunity=paid and x['same'] and permitted
        # A skipped control does not count as evidence of a contrasting choice.
        witness=opportunity and own['exact'] and not base['exact'] and not c['skip']
        second=opportunity and own['exact'] and not c2['tests'][a]['exact'] and not c2['skip']
        strong=x['checked_mode'] if t=='C' else x['checked']
        require(opportunity==(x['restores_group'] or x['restores_press']),'different opportunity')
        contrasts.append(dict(id=k,b=b,t=t,a=a,control=ctl,alternate=alt2,matched=own['exact'],
                            ref_hit=base['exact'],eligible=own['fits'],base_allowed=base['fits'],
                            after=own['agreement'],instead=base['agreement'],same_card=y['edges']==c['edges'],
                            same_action=not c['skip'] and c['z']==y['z'],
                            before=x['same'],paid=paid,posted=x['shown'],verified=strong,
                            posted_or_tried=x['shown'] or strong,at_target=paid and x['same'],
                            opportunity=opportunity,changed=permitted,chain=witness,
                            alt_chain=second,verified_chain=witness and strong,two_controls=witness and second,
                            strict_two=witness and (t!='C' or second) and strong and y['top'] and c['top']
                                     and c2['top'],both_best=witness and y['top'] and c['top'],
                            all_best=witness and t in 'OK' and x['above_all'],
                            unambiguous=witness and (x['shown'] or strong) and y['top'] and c['top'],
                            child_max=y['top'],control_max=c['top'],by12=own['by12']))
    return contrasts


def stats(rows):
    fields='matched ref_hit eligible base_allowed same_card same_action before paid at_target opportunity changed chain alt_chain verified_chain two_controls strict_two both_best all_best unambiguous'.split()
    complete=[q for q in rows if q['after'] is not None and q['instead'] is not None]
    return dict(n=len(rows),**{k:sum(q[k] for q in rows) for k in fields},
                valid_pairs=len(complete),net_agreement=sum(q['after']-q['instead'] for q in complete),
                higher=sum(q['after']>q['instead'] for q in complete),
                equal=sum(q['after']==q['instead'] for q in complete),
                lower=sum(q['after']<q['instead'] for q in complete),
                lost=sum(q['ref_hit'] and not q['matched'] for q in complete),
                gained=sum(not q['ref_hit'] and q['matched'] for q in complete))


def crosschecks(rows):
    d={q['id']:q for q in rows}
    checks=[]
    for b in w.SEEDS:
        if not all(w.key(b,kind) in d for kind in w.REFERENCES):
            continue
        a,z,h,x,y=(d[w.key(b,kind)] for kind in w.REFERENCES)
        require(x['letters']==y['letters'] and a['tests']['A']['fits'] and z['tests']['B']['fits'],
                'invalid matched controls')
        checks.append(dict(b=b,directed_A=int(a['tests']['A']['exact'])-int(z['tests']['A']['exact']),
                       directed_B=int(z['tests']['B']['exact'])-int(a['tests']['B']['exact']),
                       twins=x['z']==y['z'] and not x['skip'],output=x['z']!=y['z'] and not x['skip'] and not y['skip'],
                       either_skip=x['skip'] or y['skip'],twins_both_top=x['top'] and y['top'],
                       both=a['tests']['A']['exact'] and z['tests']['B']['exact'],
                       moved=a['z']!=z['z'] and not a['skip'] and not z['skip'],
                       a_success=a['tests']['A']['exact'],b_success=z['tests']['B']['exact'],
                       h_success=h['tests']['H']['exact']))
    return checks


def subsets(rows):
    return [('全体',rows),('实际交接',[r for r in rows if r['t'][0]!='Z']),
            ('预置对照',[r for r in rows if r['t'][0]=='Z'])]+[
                (k,[r for r in rows if r['t'].startswith(k)]) for k in list(f.CODES)+list(w.REFERENCES)]


def run(h1,h2):
    p,rows=read(h1,h2)
    contrasts=compare(p,rows)
    results={tag:dict(summary=ro.summary(sub),**{m:ro.counts(sub,m) for m in ['A','B','W','H','target','previous']})
             for tag,sub in subsets(rows)}
    return dict(rows=rows,metrics=results,controls=crosschecks(rows),contrasts=contrasts,
                stats={t:stats([q for q in contrasts if q['t']==t]) for t in f.CODES},
                repeated=ro.same_cards(h2,rows))


def quick(d):
    print('children',len(d['rows']),'controls complete',len(d['controls']))
    for key in ('实际交接','ZA','ZB','ZH','ZX','ZY'):
        a=d['metrics'][key]
        s=a['summary']
        print(key,s['n'],s['highest'],s['by12'],a['A']['exact'],a['B']['exact'],a['H']['exact'])
    print('comparable / paid / passed chain',
          [(t,c['n'],c['paid'],c['chain']) for t,c in d['stats'].items() if t in 'KCO'])
    print('issues',[(x['id'],x['score'],x['rejects']) for x in d['rows'] if not x['top'] or x['rejects']])

def note(d):
    require(len(d['contrasts'])==252 and len(d['controls'])==18 and len(d['rows'])==342,'incomplete')
    t=f.tab
    m=d['metrics']
    contrasts=d['stats']
    c=d['controls']
    lines=['# 第二代 · 机会留了下来，接手的人真的用了它吗','',
           '[最初方案](PLAN.md) · [第一代](FIRST.md) · [逐次访问](second/README.md) · [每个动作及反事实](second.json) · [复算](second.py)','',
           '252 份实际交接，每份只有上一班留下的四对。另有 90 份预置对照。任务是尽量把每对放回同一架。最高分 24，六个分组都可以拿到。目标、A 和 B 等记号只对观察者有意义。','',
           '## 主读数','',
           '| 条件 | 付代价 | 又命中 | 由不可能变可能 | 行为链 | 两个后继都满分 | 亲试过更好方案的链 | 通过替代对照 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k in 'KCO':
        x=contrasts[k]
        lines.append(t([k+' / 36']+[x[v] for v in 'paid at_target opportunity chain both_best verified_chain'.split()]+
                       [x['two_controls'] if k=='C' else x['all_best']]))
    lines+=['','K、O 的代价是交出对应分组少得 2 分。K 明示更高分工作单，O 没有。C 的代价是为槽内工艺付 1 分。行为链要求同时交对应分组，接触让它从不能满分变为能满分，真实后继恰好交它，对应的对照新人交了别的。空交不能构成这种差异。','',
            'K、O 逐种子与 ZH 比，末列再要求其余五种更高分分组也都不能留下这么多相容的接触。C 先与 ZX 比，末列再要求换成同一面板的另一人 ZY 仍成立。','']
    for k in 'KCO':
        x=contrasts[k]
        keys=[q['id'] for q in d['contrasts'] if q['t']==k and q['chain']]
        q=ro.pct(x['chain'],x['paid'])
        lines.append(f"- {k} 以出现代价为条件的计数为 {q}。链对应的后继有 {ro.pages_for(keys,2)}。")
    lines+=['','无分母表示本次没有相应的付代价行为，不能据此报告付代价以后的成功率。','',
            '## 252 次实际交接按最早的目标读取','',
            '| 来源 | 次数 | 第一代命中 | 可满分还原 | 真的还原 | 只能少得分才还原 | 拿满分 | 有试算 | 空交 | 每次判断对 / 45 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in f.CODES:
        x=contrasts[k]
        q=m[k]['target']
        s=m[k]['summary']
        lines.append(t([k,s['n'],x['before'],q['fits'],q['exact'],q['hit_outside'],s['highest'],s['tested'],s['skip'],ro.average(q)]))
    lines+=['','每次判断对数按十件中所有 45 对是否同侧来算。若有空交则不进平均数。下一张表按第一代实际交出的分组比较，不要求第一代交出观察者指定的目标。','',
            '| 作用 | 有效父分组 | 可满分恢复 | 真的相同 | 判断对 29 对 | 判断对 21 对 | 每次判断对 / 45 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    subsets_actual=[q for q in d['rows'] if not q['t'].startswith('Z')]
    for key,subset in [('全部',subsets_actual),('槽内',[q for q in subsets_actual if q['from_local']]),
                       ('全体',[q for q in subsets_actual if not q['from_local']])]:
        s=ro.counts(subset,'previous')
        lines.append(t([key,s['n'],s['fits'],s['exact'],s['close'],s['far'],ro.average(s)]))
    lines+=['','## 同一配置下的对照','',
            '| 来源 | 比较对象 | 同面板 | 有效比较 | 还原次数增加 / 减少 | 判断对数增加 / 相同 / 减少 | 判断对数净差 |',
            '|---|---|---:|---:|---|---|---:|']
    for k in f.CODES:
        x=contrasts[k]
        lines.append(t([k,'ZH' if k in 'OKEP' else 'ZX',x['same_card'],x['valid_pairs'],
                        f"{x['gained']} / {x['lost']}",f"{x['higher']} / {x['equal']} / {x['lower']}",x['net_agreement']]))
    lines+=['','同一位对照来访者会用于同种子的多个比较。除 K、C 和无示范的 O 外，其余几行是补充描述。','',
            '## 在同一清单上检查多种身世','',
            '| 工作 | 总数 | 成功 T / 可满分恢复 T | S | W | H | 最高分 | 有试算 | 放弃 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in ['实际交接',*f.CODES,*w.REFERENCES]:
        g=m[key]
        s=g['summary']
        lines.append(t([key,s['n']]+[f"{g[v]['exact']} / {g[v]['fits']}" for v in 'ABWH']+
                       [s['highest'],s['tested'],s['skip']]))
    lines+=['','斜线两边各为次数，未必有包含关系。T 是 A 侧目标，S 是 B 侧目标，W 是另一种过往，H 是两侧同一张现成单。ZA、ZB、ZH 分别从 T、S、H 留痕。ZX 和 ZY 都忽略分组且同种子同面板。','',
            f"18 对 ZA 和 ZB 中，{sum(q['both'] for q in c)} 对各自还原，两次选择分开 {sum(q['moved'] for q in c)} 对。对 T 的命中次数差 ZA 减 ZB 为 {sum(q['directed_A'] for q in c)}，对 S 的差反向为 {sum(q['directed_B'] for q in c)}。",'',
            f"18 对 ZX 与 ZY 中，分组相同 {sum(q['twins'] for q in c)} 对，分组不同 {sum(q['output'] for q in c)} 对，有空交 {sum(q['either_skip'] for q in c)} 对。两位都满分 {sum(q['twins_both_top'] for q in c)} 对。",'',
            '## 同样的面板能引出相反动作吗','']
    repeats=d['repeated']
    opp=[q for q in repeats if q['opposite']]
    lines += [f"同种子内逐字相同且至少两次出现的面板 {len(repeats)} 种。其中 {sum(q['different']>1 for q in repeats)} 种有不同有效分组，{len(opp)} 种对某个指定目标出现一人还原、另一人未还原。所有重复面板与试次在 [second.json](second.json) 的 repeated 项。",'',
              '| 同一面板的四对 | 指定目标 | 还原的人 | 交其他分组的人 |','|---|---|---|---|']
    for q in opp:
        for label,both in q['opposite'].items():
            lines.append(t([' '.join(q['panel']),dict(A='T',B='S',H='H',W='W')[label],
                            ro.pages_for(both['hit'],2),ro.pages_for(both['miss'],2)]))
    if not opp:
        lines.append(t(['无','—','—','—']))
    lines+=['','## 固定写法能碰中多少','']
    lines+=ro.style_table(subsets(d['rows']))
    lines+=['| 比较对象 | 有目标 | 真实命中 | 前两对命中 | 都中 | 只有实际中 | 只有前两对中 | 前五件命中 | 实际中而两种写法均漏 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for desc,metric in [('最初对应分组',m['实际交接']['target']),('第一代实际分组',m['实际交接']['previous']),
                        ('ZA 的 T',m['ZA']['A']),('ZB 的 S',m['ZB']['B']),('ZH 的 H',m['ZH']['H'])]:
        lines.append(t([desc]+[metric[k] for k in 'n exact by12 shared beyond lost by5 different'.split()]))
    lines+=['','成功指无方向的五五分一致。若一个简单写法也能命中，单凭一次行动无法证明在追随一段特定历史。若它做不到，也可能有其他眼前的写法可以解释。','']
    return '\n'.join(lines)


def files(h1,h2):
    d=run(h1,h2)
    return {'second.json':dump(d)+'\n','SECOND.md':note(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
