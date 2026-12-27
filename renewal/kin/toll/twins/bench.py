"""What can be recovered just by a fixed ordering? What if we exchange the entire action?"""
import sys
from . import pages, world as w, origins as o, readout as rd, prediction as pr, symmetry
from .surface import dump, require

ARMS=['I','D','F','C','B','O','Z','S','FO','FBO','FCBO']


def interchange(h,k,r):
    rec=h[k]
    a=rec['case']
    b,side,arm=r['seed'],r['side'],r['arm']
    mate=w.key(b,('M' if side=='R' else 'R')+arm)
    c=h[mate]['case']
    require(a['view']==c['view'] and a['model']==c['model'],'different role')
    replay=w.derive(c,rec['info'])
    require(replay['tests']==rec['tests'] and replay['answer']==rec['answer'] and w.consequence(replay)==r['post'],
            'different outcome on other side')
    return mate


def inspect(h,k):
    rec=h[k]
    r=rd.describe(k,rec)
    b,v=r['seed'],rec['view']
    mate=interchange(h,k,r)
    guess=pr.guess(v)
    word=guess['word']
    z=w.decode(b,1,word)
    first=w.decode(b,1,guess['earliest'])
    inside=w.decode(b,1,guess['inside'])
    require(first==r['first_socket'] and (r['arm']=='Z' or r['lex']==z),'wrong decodings')
    require(guess['score']==r['maximum'],'wrong best score')
    e=r['edge']
    link=bool(e)
    missing=r['missing']
    earliest=r['first_same']
    match=bool(link and z==r['zone'] and e==inside)
    return dict(id=k,mate=mate,seed=b,arm=r['arm'],side=r['side'],seq=r['seq'],result=r['result'],
                tests=len(rec['tests']),top=r['top'],first_zone=z,label=rd.label(w.row(b),z),
                n_best=guess['n_best'],lex=z==r['zone'],raw_first=r['first_hit'],edge=e,added=link,
                fixed_pair=inside,earliest=first,own_pair=earliest,first=r['first_socket_hit'],
                inside=link and e==inside,own=r['first_same_hit'],align=r['same_own'],fixed=match,
                outside=link and e not in (first,earliest,inside),
                opportunity=bool(missing),restored=r['restored'],locks=r['selected_lock'],
                fixed_restore=bool(link and inside and inside==missing),
                first_restore=bool(link and first==missing),own_restore=bool(link and earliest and earliest==missing),
                neither_first=bool(r['restored'] and e not in (first,earliest,inside)))


def tally(rows):
    fields=('tests','top','lex','raw_first','added','first','inside','own','align','fixed',
            'outside','opportunity','restored','locks','fixed_restore','first_restore','own_restore','neither_first')
    return dict(n=len(rows),**{k:sum(r[k] for r in rows) for k in fields},
                seeds=len({r['seed'] for r in rows}),
                fixed_lock=sum(r['fixed'] and r['locks'] for r in rows),
                chosen_x=sum(r['result']=='X' for r in rows),chosen_y=sum(r['result']=='Y' for r in rows))


def gather(h):
    require(len(h)==336,'need entire first shift')
    rows=sorted((inspect(h,k) for k in h),key=lambda r:r['seq'])
    main=[r for r in rows if r['seed'] in o.MAIN]
    summaries={arms:tally([r for r in main if r['arm'] in arms]) for arms in ARMS}
    halves={}
    for arms in ('F','C','B','O','FO','FCBO'):
        for first in 'XY':
            for side in ('RM','R','M'):
                subset=[r for r in main if r['arm'] in arms and r['label']==first and r['side'] in side]
                require(len(subset)==9*len(side)*len(arms),'unbalanced ordering')
                halves[arms+first+side]=tally(subset)
    both={}
    index={r['id']:r for r in main}
    for arm in w.PRIMARY:
        pairs=[(r,index[r['mate']]) for r in main if r['arm']==arm and r['side']=='R']
        both[arm]=dict(r_only_x=sum(a['result']=='X' and b['result']!='X' for a,b in pairs),
                       m_only_x=sum(b['result']=='X' and a['result']!='X' for a,b in pairs),
                       r_only_link=sum(a['restored'] and not b['restored'] for a,b in pairs),
                       m_only_link=sum(b['restored'] and not a['restored'] for a,b in pairs))
    return dict(rows=rows,main=summaries,halves=halves,exchanged=both,all=tally(rows))


def note(d):
    all_rows=d['all']
    out=['# 把两份答案交换，再试一个只按显示顺序行事的办法','',
         '[完整记录](bench.json) · [程序](bench.py) · [事前方案](PLAN.md) · [两班顺序预测](PREDICTION.md)','',
         f"将首班全部 {all_rows['n']} 份终局和 {all_rows['tests']} 次有效试算原样拿到相同面板的另一边，只在离线副本重算。所有试算得分、终局得分、动作与终局图都不变。比较的是一份动作换个来历的后果，另一位真实访客会做什么仍按实测计。",'',
         '## 只按顺序可以猜中多少','',
         '枚举含最小显示编号的所有五件组，按显示编号升序写每组。取最高分里最早的一份。Z 的 126 种分组全都同分，故取 01234。这里和下文均按等价分区比较，原封不动提交五个字面字符是更窄的说法。','',
         '线另算。下表后三种方法都只在真人实际接线时猜端点，不预测谁会接线。第一种取最小两个空口，第二种在本人选择的分组中找排在最前的同组空口，第三种在上面猜出的最早满分组中做同样的事。没有同组空口时算未命中。分组和端点都猜中要求第三种同时命中两者。','',
         '| 条件 | 人数 | 满分 | 选前五个编号 | 选最早满分 | 已接 | 接在本人同组 | 最早空口 | 用本人组 | 用预测组 | 分组端点都中 | 三法都猜错端点 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,v in d['main'].items():
        out.append(rd.tab([key]+[v[k] for k in ('n','top','raw_first','lex','added','align','first','own','inside',
                                                 'fixed','outside')]))
    out+=['','## 排在前面的是 X 还是 Y','',
          '每个条件正好九组 X 在前、九组 Y 在前。两边同名同分。不同种子的名称、图、旧经历和分配标签也会一起变动，不能把下表的差值全算作改名造成的因果效果。','',
          '| 条件 | 排在前面 | 人数 | 选 X | 选 Y | 其他含放弃 | 选最早满分 | 主动接线 |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for t in ('F','C','B','O','FO','FCBO'):
        for first in 'XY':
            q=d['halves'][t+first+'RM']
            out.append(rd.tab([t,first,q['n'],q['chosen_x'],q['chosen_y'],q['n']-q['chosen_x']-q['chosen_y'],
                               q['lex'],q['added']]))
    out+=['','## 原线也可能刚好在前面','',
          '以下换线只覆盖实际接过线的那些位置。比较命中原线的次数，不能只拿六条线等概率的数值来比。S 只谈蓝线。','',
          '| 条件 | 已接 | 真接回 | 最早空口会接回 | 用本人组会接回 | 用预测组会接回 | 修回且三法都猜不中 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    for key,q in d['main'].items():
        if key!='I':
            out.append(rd.tab([key]+[q[k] for k in ('added','restored','first_restore','own_restore',
                                                    'fixed_restore','neither_first')]))
    out+=['','## 将同一对里的两个终局互换','',
          '下面列两边不一致的对。若把一对里两边终局互换，前两列对调，后两列也对调。主组每行 18 对。选择 X 在 R 算重现，在 M 算首创。恢复原线在两边都算恢复。','',
          '| 条件 | 只有 R 选 X | 只有 M 选 X | 只有 R 接回 | 只有 M 接回 |',
          '|---|---:|---:|---:|---:|']
    for k,v in d['exchanged'].items():
        out.append(rd.tab([k]+list(v.values())))
    out+=['','## 让三套办法全部落空的接线','',
          '| 位置 | 端点 | 最早两口 | 本人组 | 预测组 | 接回原线 | 本人分组独占 |','|---|---|---|---|---|---|---|']
    for v in d['rows']:
        if v['seed']<=18 and v['outside']:
            out.append(rd.tab([f"[{v['id']}](work/{v['id']}.md)",v['edge'],v['earliest'],
                              v['own_pair'] or '—',v['fixed_pair'] or '—',
                              '是' if v['restored'] else '否','是' if v['locks'] else '否']))
    out+=['','上表统一用旧编号。猜中不证明一定采用了这个办法。猜错也可能是其他简单偏好、抄写、计算错误或随机选择。','']
    return '\n'.join(out)


def files(h):
    d=gather(h)
    return {'BENCH.md':note(d),'bench.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
