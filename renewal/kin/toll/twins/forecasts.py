"""Readable, pre-handoff forecast ledger and a separate scorecard after the visits."""
import sys
from . import pages, world as w, readout as rd, prediction, symmetry, successors
from .surface import dump,require


# References to notes that discussed these cases before the second shift began.
NOTES={
    '304-same-repair':['06-RO','06-MO'],
    '300-first-unwritten':['13-RB','13-RF','13-MO'],
    '309-against-its-maker':['10-RB','10-MO','13-MB'],
    '312-last-digit':['16-RB','16-MB'],
    '316-pasts-trade-places':['15-RO','15-MO'],
    '320-it-went-both-ways':['15-RF','15-MB'],
    '306-repair-by-someone-else':['17-RF','17-MB'],
    '321-eight-tries':['17-RO'],
    '323-six-in-a-row':['18-RF','18-RB','18-RO','18-MF','18-MB','18-MO'],
    '324-first-choice-never-made':['07-RB'],
    '325-both-branches':['08-MF','08-MB','13-RO']}


def word(q):
    return q['target']+' '+q['word']


def ledger(h):
    first=successors.normalized(h)
    estimates=prediction.after(h)
    rows=[]
    for key,parent in sorted(first.items()):
        if parent['seed']>18 or parent['arm'] not in w.CARRY:
            continue
        v,n=estimates[key+'V'],estimates[key+'N']
        rows.append(dict(key=key,parent=parent['result'],edge=parent['edge'],effect=parent['effect'],
                    v=word(v),n=word(n),diff=v['z']!=n['z'],vn=v['n_best'],nn=n['n_best']))
    require(len(rows)==108 and len(estimates)==252,'forecast ledger')
    return rows,estimates


def book(h):
    rows,est=ledger(h)
    out=['# 交接前写好的 252 份预测','',
         '[实际接线](WORK.md) · [原先七个分支的计算](PREDICTION.md) · [每份目标](advance.json) · [规则](prediction.py)','',
         '此时第一班已经封存，下一班还没有进入。预先用实际终局配题。按新字母将每个候选分组写成含 A 的一组，组内升序。在能得最高分的分组中，取字典序最早的那份。这个办法只用后人能看到的题目，不使用前人的选择或 X、Y 标签。下表的标签是核对完才附加的。','',
         '## 哪些位置预计会换答案','',
         '| 接线后果 | 对数 | 预测不同 | 其中 N 为 X、V 为 Y | 其中 N 为 Y、V 为 X |',
         '|---|---:|---:|---:|---:|']
    for k in ('none','both','neither','X','Y','all'):
        sub=[r for r in rows if k=='all' or r['effect']==k]
        out.append(rd.tab([k,len(sub),sum(r['diff'] for r in sub)] +
                     [sum(r['n'][0]+r['v'][0]==ab for r in sub) for ab in ('XY','YX')]))
    out+=['','## 108 对','',
          'V 收到真正的终局，N 不带本次接线，二者分别由不同的新人完成。none 没接，both 仍保两解，neither 两解均无法全保。端点按旧编号列。other 是不属于 X 和 Y 的分组。','',
          '| 前人 | 交的组 | 接线 | 后果 | V 预测 | V 最优解数 | N 预测 | N 最优解数 |',
          '|---|---|---|---|---|---:|---|---:|']
    for row in rows:
        out.append(rd.tab([successors.link(row['key'],True),row['parent'],row['edge'] or '—',row['effect'],
                           row['v'],row['vn'],row['n'],row['nn']]))
    out+=['','## 36 次装置校准','',
          '下面的两个分支由装置安排，后人能否辨别唯一最优解另看。','',
          '| 组 | 还原线 | LX 预测 | 非原线 | LY 预测 |',
          '|---|---|---|---|---|']
    for b in range(1,19):
        x,y=est[w.key(b,'LX')],est[w.key(b,'LY')]
        out.append(rd.tab([b,x['edge'],word(x),y['edge'],word(y)]))
    out+=['','在旧记录里专门提过的题目将在换班后列实际结果。不能按预测是否成立挑题。预测本身只有 252 份，以下只是其中的索引。','']
    for note,ids in NOTES.items():
        require(set(ids)<={r['key'] for r in rows},'wrong claim')
        out.append(f"- [记录 {note[:3]}](../../../../fieldnotes/{note}.md)　"+'、'.join(ids))
    return '\n'.join(out+[''])


def score(h,k):
    rows,est=ledger(h)
    actual=successors.normalized(k)
    named={key for values in NOTES.values() for key in values}
    def hit(key):
        return actual[key]['zone']==est[key]['z']
    def text(key):
        v=actual[key]
        return successors.link(key)+' '+(rd.render(v['seed'],2,v['zone']) if v['zone'] else '放弃')
    out=['# 实访逐项对照先前的预测','',
         '[换班前已写入的全部预测](FORECASTS.md) · [全班记录](SUCCESSORS.md) · [核对程序](forecasts.py)','',
         '首班时留意到的例子集中列在前面。命中要求五五分完全一致，交换两区和组内换次序等价。未命中包含另一份同样好的分法及没有拿到最高分的情况。','',
         '| 记录 | 前人 | 预测 V | 实际 V | 预测 N | 实际 N | 对上几位 |',
         '|---|---|---|---|---|---|---:|']
    for note,ids in NOTES.items():
        for key in ids:
            v,n=key+'V',key+'N'
            out.append(rd.tab([f"[{note[:3]}](../../../../fieldnotes/{note}.md)",successors.link(key,True),
                               word(est[v]),text(v),word(est[n]),text(n),int(hit(v))+int(hit(n))]))
    out+=['','## 同时列入之前没有单独挑出的访问','',
          '这里以单个后人的交件为分母。两种来历、不同接线和校准会有同题重复。','',
          '| 范围 | 位置 | 完全吻合 | 同分另一解 | 未拿满分 |',
          '|---|---:|---:|---:|---:|']
    samples=[('有索引的留线和撤线',[q for q in est if q[:-1] in named]),
             ('其余留线和撤线',[q for q in est if q[-1] in 'VN' and q[:-1] not in named]),
             ('装置校准',[q for q in est if q[-2]=='L']),('全体',list(est))]
    require(sum(len(y) for _,y in samples[:3])==len(est),'double counted')
    for label,subset in samples:
        out.append(rd.tab([label,len(subset),sum(hit(q) for q in subset),
                     sum(not hit(q) and actual[q]['top'] for q in subset),
                     sum(not actual[q]['top'] for q in subset)]))
    out+=['','## 最优不止一个时','',
          '当最高分只有一个分法时，按字典序取最早这个细节根本没有作用。因此单列有多种最优答案的题。','',
          '| 最优分组数 | 人数 | 选最早一份 | 选其余最优 | 未拿满分 |',
          '|---:|---:|---:|---:|---:|']
    for n in sorted({v['n_best'] for v in est.values()}):
        sample=[q for q,v in est.items() if v['n_best']==n]
        out.append(rd.tab([n,len(sample),sum(hit(q) for q in sample),
                    sum(not hit(q) and actual[q]['top'] for q in sample),sum(not actual[q]['top'] for q in sample)]))
    out+=['','## 哪些实际分组和预测不同','',
          '| 位置与实答 | 预测 | 得分 | 最高 | 选了另一个满分解 |','|---|---|---:|---:|---|']
    for key in sorted(est):
        if hit(key):
            continue
        v=actual[key]
        out.append(rd.tab([text(key),word(est[key]),v['score'],v['maximum'],'是' if v['top'] else '否']))
    out+=['','这个检查从前人真留下的图起算，已经知道接了哪一条。它能预测后人，不等于也能预测前人会不会接、接在哪儿。','']
    return '\n'.join(out)


def files(h,k=None):
    if k is None:
        return {'FORECASTS.md':book(h)}
    return {'SCORECARD.md':score(h,k)}


if __name__=='__main__':
    docs=files(pages.replay(1),pages.replay(2) if '--next' in sys.argv else None)
    symmetry.check_files(docs,'--write' in sys.argv)
