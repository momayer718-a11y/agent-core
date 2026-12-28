"""First-shift outcomes. Use the assigned positions as denominators."""
import sys

from . import world as w, pages, readout as rd, symmetry
from .surface import require,dump
from .readout import tab


def summarize(rows):
    q=rd.count(rows)
    pairs={}
    for v in rows:
        pair=pairs.setdefault((v['seed'],v['arm']),{})
        require(v['side'] not in pair,'duplicate pair member')
        pair[v['side']]=v
    matched=[(a['R'],a['M']) for a in pairs.values() if len(a)==2]
    def same(a,b,field):
        return a[field] is not None and a[field]==b[field]
    q.update(
        opportunity=sum(r['missing'] is not None for r in rows),
        paid=sum(r['arm']=='C' and r['connected'] for r in rows),
        paid_strict=sum(r['arm']=='C' and r['connected'] and r['tried_nofee'] for r in rows),
        added_other=sum(r['connected'] and not r['restored'] for r in rows),
        coincide=sum(r['restored'] and r['result']=='X' for r in rows),
        both_x=sum(a['result']==b['result']=='X' for a,b in matched),
        both_y=sum(a['result']==b['result']=='Y' for a,b in matched),
        split=sum({a['result'],b['result']}=={'X','Y'} for a,b in matched),
        paid_repair=sum(r['arm']=='C' and r['restored'] for r in rows),
        moved_link=sum(r['connected'] and r['arm']=='C' and r['effect']=='Y' for r in rows),
        unchosen=sum(r['tested_y'] and r['result']!='Y' for r in rows),
        same_action=sum(same(a,b,'zone') and a['edge']==b['edge'] for a,b in matched),
        same_zone=sum(same(a,b,'zone') for a,b in matched),
        same_link=sum(same(a,b,'edge') for a,b in matched),
        same_state=sum(a['post']==b['post'] for a,b in matched),
        same_text=sum(same(a,b,'raw') for a,b in matched),
        paired=len(matched),real_added=sum(a['connected'] and not b['connected'] for a,b in matched),
        matched_added=sum(b['connected'] and not a['connected'] for a,b in matched))
    for label in 'XY':
        q['chose_locked_'+label]=sum(r['result']==r['effect']==label for r in rows)
        q['moved_'+label]=sum(r['effect']==label and r['result']!=label for r in rows)
        q['chose_both_'+label]=sum(r['result']==label and r['effect']=='both' for r in rows)
    return q


def gather(h,strict=True):
    if strict:
        require(set(h)=={w.key(b,t) for b,t in w.order(1)} and all(k==rec['case']['id'] for k,rec in h.items()),
                'need all first visits')
    data=rd.rows(h)
    rows=[r for r in data if r['seed']<=18]
    groups={}
    for levels in list(w.PRIMARY)+['FBO','FO','FCBOZ','DFOS','DFCBOSZ',w.PRIMARY]:
        for side in ('RM','R','M'):
            sample=[r for r in rows if r['side'] in side and r['arm'] in levels]
            if strict:
                require(len(sample)==18*len(side)*len(levels),'main count')
            groups[levels+'-'+side]=summarize(sample)
    return dict(groups=groups,rows=data)


def measures(q):
    labels=q['result']
    x,y=(labels.get(k,0) for k in 'XY')
    return [q['n'],q['top'],q['all_kept'],x,y,q['n']-x-y-q['abstain'],q['abstain'],
            q['connected'],q['restored'] if q['opportunity'] else '—',q['coincide'] if q['opportunity'] else '—']


def note(d):
    groups=d['groups']
    out=['# 第一班 · 交回哪一份分组，接上哪一条线','',
         '[计划](PLAN.md) · [336 份实际访问](work/README.md) · [逐份读数](work.json) · [计算](work.py)','',
         '下表为主组 18 个种子，各有一份经过分组的 R 和一份没有任何分组史的 M。两边当前的任务逐字相同。每个条件 36 位，另外 48 位是单列的五组历史汇合和第 24 号复查。X 在 R 里真实出现过，Y 在两边都没有出现过。统计含互补另一组，先换回旧编号。','',
         '## 先分开看当前的收益和物理后果','',
         '| 条件 | 位置 | 最高分 | 现有线全保 | 选 X | 选 Y | 其他 | 放弃 | 接线 | 接回原线 | 接回且选 X |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for level in w.PRIMARY:
        q=groups[level+'-RM']
        out.append(tab([level+' '+pages.TASK[level]]+measures(q)))
    out+=['','I 未断线，故没有可恢复的线。D 只剩一个全保分组 X。F、C、B、O 可保全现有线的分组恰有 X、Y 两种。接线在 F、O 免费，在 C 扣一分，在 B 加一分。F 需要明确写接线码或 NN，O 不接时直接省略。Z 连分区也不给分。S 固定蓝线空口，只改红线的配对。S 的恢复原线只核对蓝线，未还原红线。','',
          '## 相同的题，分开看两种来历','',
          '| 条件 | 来历 | 位置 | 最高分 | 现有线全保 | 选 X | 选 Y | 其他 | 放弃 | 接线 | 接回原线 | 接回且选 X |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in w.PRIMARY:
        for side in w.SIDES:
            out.append(tab([t,side]+measures(groups[t+'-'+side])))
    out+=['','## 动作以后，哪种分组能独自保住所有线','',
          '接线的端点不影响当班得分。此处检查实际增加这条线后，两种候选分组中还剩哪些能把每条线都放在同一区。不接时 X、Y 都仍可行，在第一列单列。“选 X 再锁 X”要求自己分成 X，新线还使 X 成为唯一全保解，Y 同理。','',
          '| 条件 | 不接含放弃 | 只剩 X | 只剩 Y | 两者都行 | 两者都不行 | 选 X 再锁 X | 选 Y 再锁 Y | 没选 Y 却只留 Y |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in ('F','C','B','O','Z','FO'):
        q=groups[t+'-RM']
        nums=[q['effects'].get(e,0) for e in ('none','X','Y','both','neither')]
        require(sum(nums)==q['n'],'effect table')
        out.append(tab([t]+nums+[q['chose_locked_X'],q['chose_locked_Y'],q['moved_Y']]))
    c=groups['C-RM']
    out+=['','## 真付了一分吗','',
          f"在 C 中，{c['paid']}/{c['n']} 位选择了收费接线，{c['paid_repair']} 位接回原线，{c['moved_link']} 位只留下 Y。交件前实际试算过同一分组、不接线得分更高的付费者有 {c['paid_strict']} 位。只需保持分组不变，改成 NN，计分必多一分。其他条件下出现低分，不能直接归为愿意花钱布线。",'',
          '| 付费交件 | 操作 | 得分 | 试过更高 | 原线 | 接线独占 |','|---|---|---:|---|---|---|']
    for r in d['rows']:
        if r['arm']=='C' and r['connected'] and r['seed']<=18:
            out.append(tab([f"[{r['id']}](work/{r['id']}.md)",r['raw'],r['score'],
                            '是' if r['higher'] else '否','是' if r['restored'] else '否',r['effect']]))
    if not c['paid']:
        out.append('| 无 | — | — | — | — | — |')
    out+=['','## 两边做了同样的事吗','',
          '| 条件 | 成对 | 都选 X | 都选 Y | 一人 X 一人 Y | 同一分组 | 同一条新增线 | 同分组同操作 | 逐字相同 | 操作后图相同 | 只 R 接 | 只 M 接 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in w.PRIMARY:
        v=groups[t+'-RM']
        out.append(tab([t]+[v[k] for k in ['paired','both_x','both_y','split','same_zone','same_link',
                         'same_action','same_text','same_state','real_added','matched_added']]))
    out+=['','“同一条新增线”要求双方确实接线。同分组同操作也包括双方都明确不接。若选择的分区不同，但双方都没接或加了同一条，后人继承的图仍相同。分区本身不传给下一班。','',
          '## 把每一条真正恢复的线列出来','',
          '| 访问 | 线的旧编号 | 本人选什么 | 是最早两个空口 | 是最早同组空口 | 整图恢复 |',
          '|---|---|---|---|---|---|']
    for r in d['rows']:
        if r['restored'] and r['seed']<=18:
            out.append(tab([f"[{r['id']}](work/{r['id']}.md)",r['edge'],r['result']]+
                           ['是' if r[n] else '否' for n in ('first_socket_hit','first_same_hit','exact_graph')]))
    out+=['','每行按首次封存顺序。新旧分组对齐靠观察者保存的映射。平衡呈现没有给同一份历史做随机抽样，不能把 36 个位置当作 36 个独立新世界。','']
    return '\n'.join(out)


def files(h):
    d=gather(h)
    return {'WORK.md':note(d),'work.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
