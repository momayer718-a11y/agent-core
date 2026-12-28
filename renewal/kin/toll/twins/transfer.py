"""Re-score the same choice under both panels. Only actual actions count as visits."""
import sys
from . import pages, readout as rd, successors as sc, world as w, origins as o, check, symmetry
from .surface import dump, require


def possibilities(seed,view):
    scores={z:check.independent(rd.render(seed,2,z),view)['score'] for z in o.CUTS}
    require(len(scores)==126,'invalid universe')
    cap=max(scores.values())
    return scores,cap,sorted(z for z,v in scores.items() if v==cap)


def one(j,previous,current,k):
    a,v,n=previous[j],current[j+'V'],current[j+'N']
    b=a['seed']
    sv,vm,win=possibilities(b,k[j+'V']['view'])
    sn,nm,bare=possibilities(b,k[j+'N']['view'])
    require(bare==sorted(a['best'])==sorted(n['best']) and win==sorted(v['best']), 'maxima')
    require(nm==27 and set(sv[z]-sn[z] for z in sn)==({0,1} if a['edge'] else {0}),
            'other changes')
    if a['edge']:
        require(all(sv[z]-sn[z]==int(o.same(z,a['edge'])) for z in sn),'wrong endpoints')
    new=sorted(set(win)-set(bare))
    lost=sorted(set(bare)-set(win))
    require((len(new),len(lost))=={'none':(0,0),'both':(0,0),'X':(0,1),
                                  'Y':(0,1),'neither':(2,0)}[a['effect']], 'different universe')
    def trace(t):
        z=t['zone']
        return dict(z=z,word=rd.render(b,2,z) if z else None,n=sn.get(z,0),v=sv.get(z,0),
                    n_top=z in bare,v_top=z in win,promoted=z in new,demoted=z in lost)
    origin,kept,undo=map(trace,(a,v,n))
    require(kept['v']==v['score'] and undo['n']==n['score'] and
            (not a['zone'] or origin['n']+int(bool(a['edge']) and a['arm']=='B')==a['score']),
            'did not reproduce actual scores')
    return dict(id=j,seed=b,effect=a['effect'],edge=a['edge'],origin=origin,kept=kept,undo=undo,
                n_max=nm,v_max=vm,bare=bare,after=win,new=new,lost=lost,changed=v['zone']!=n['zone'],
                both=kept['v_top'] and undo['n_top'],
                new_v=kept['promoted'],lost_n=undo['demoted'],new_self=origin['promoted'],
                same_promoted=origin['promoted'] and origin['z']==kept['z'],
                both_portable=kept['v_top'] and undo['n_top'] and kept['n_top'] and undo['v_top'],
                both_new=kept['promoted'] and undo['n_top'],
                both_lost=kept['v_top'] and undo['demoted'])


def total(rows):
    v={key:sum(r[key] for r in rows) for key in
       ('both','changed','new_self','new_v','lost_n','same_promoted','both_portable','both_new','both_lost')}
    v.update(n=len(rows),diff_best=sum(r['changed'] and r['both'] for r in rows),
             diff_portable=sum(r['changed'] and r['both_portable'] for r in rows))
    require(v['both']==v['both_portable']+v['both_new']+v['both_lost'] and
            v['diff_best']==v['diff_portable']+v['both_new']+v['both_lost'],'not disjoint')
    return v


def gather(h,k):
    a=sc.normalized(h)
    d=sc.normalized(k)
    rows=[one(w.key(b,t[:-1]),a,d,k) for b,t in w.order(2) if t.endswith('V')]
    rows.sort(key=lambda r:r['id'])
    require(len(rows)==len({r['id'] for r in rows})==108,'missing positions')
    for r in rows:
        own=r['origin']['z']
        z=r['kept']['z']
        r['other_promoted']=[q['id'] for q in rows if q['seed']==r['seed'] and
            q['edge']==r['edge'] and q['new_self'] and z==q['origin']['z'] and own!=z]
    groups={ef:total([r for r in rows if r['effect']==ef or ef=='all'])
            for ef in ('none','both','X','Y','neither','all')}
    return dict(groups=groups,rows=rows)


def note(d):
    out=['# 同一份答案换一张图，还能拿最高分吗','',
         '[第 335 条记录](../../../../fieldnotes/335-two-wrong-answers.md) · [计算](transfer.py) · [所有前人和两位后人的逐份分数](transfer.json) · [按原位统计](SUCCESSORS.md)','',
         '这是换班中途的补查。每对用 V 和 N 两种图重算 126 种五五分，再把当班前人、V 和 N 三份实际分区各放在两张图上。只用后人的计分规则，前人若有接线奖金，在这里扣除。无人再进场。','',
         '| 留线后果 | 对数 | V 和 N 不同 | 两人均最优 | 均最优但不同 | 不同且互换仍最优 | 只 N 换图失去最优 | 只 V 换图失去最优 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,name in [('none','未接线'),('both','两解都保留'),('X','X 独占'),('Y','Y 独占'),
                     ('neither','全保解消失'),('all','合计')]:
        r=d['groups'][key]
        out.append(rd.tab([name]+[r[z] for z in
                        ('n','changed','both','diff_best','diff_portable','both_lost','both_new')]))
    out+=['','最后三列恰好分完两人均最优但交件不同的部分。新线至多让每份答案加一分。','',
          '- 新线只容许 X 或 Y 时，另一份旧最优落后一分。留线者的最优答案原本就可以拿到撤线图的最高分。这里检查的是撤线者的答案放回留线图会不会失分。',
          '- 新线让两份分组都无法全保时，最多仍保住七条线。原先两份都保持最优，新增两份与它们同分。这才有可能发生留线者的最优答案拿到撤线图上会输。',
          '- 其他两种情形，最优分组集合相同。后人仍可以交出不同的分组。','',
          '## 两解增为四个并列最优的九次交接','',
          '数字均换回旧编号。分数按撤线图、留线图排列。前人和两位后来人都列出。','',
          '| 前人 | 前人分区及分数 | 新进最优 | V 实际分区及分数 | N 实际分区及分数 | V 选新最优 |',
          '|---|---|---|---|---|---|']
    def cell(q):
        return (q['z'] or '放弃')+f" ({q['n']}, {q['v']})"
    for r in d['rows']:
        if r['new']:
            j=r['id']
            out.append(rd.tab([sc.link(j,True),cell(r['origin']),'、'.join(r['new']),
                   sc.link(j+'V')+' '+cell(r['kept']),sc.link(j+'N')+' '+cell(r['undo']),
                   '是' if r['new_v'] else '否']))
    totals=d['groups']['neither']
    others=sum(bool(r['other_promoted']) for r in d['rows'])
    out+=['',f"这类 {totals['n']} 位 V 里，{totals['new_v']} 位做出了撤线图上拿不到最高分、留线图上却最优的分组。其中 {totals['both_new']} 位对应的 N 也拿到本题最高分。",'',
          f"当班分组本来没拿到最高分、自己接线让它升到并列最优的前人共有 {totals['new_self']} 位。V 重现自己前人的这份分区有 {totals['same_promoted']} 次。V 选中另一位前人的这类分组，却不同于直接前人的有 {others} 次。这里要求两位前人留下同一张图。",'',
          '互换分组是离线算分。不能据此声称某一位换个条件一定会改选。','']
    return '\n'.join(out)


def files(h,k):
    data=gather(h,k)
    return {'TRANSFER.md':note(data),'transfer.json':dump(data)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
