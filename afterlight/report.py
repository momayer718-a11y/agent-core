"""Human-readable tables for the fixed endpoints. Works without a Git repository."""
from . import world as w,findings as study
from .surface import dump,require


def sample_link(key,caption=None):
    folder='first' if int(key.split('-')[0])<=4 else 'second'
    return '['+(caption or key)+']('+folder+'/'+key+'.md)'


def checkmark(yes):
    return '✓' if yes else '—'


def event_table(a,result):
    title={1:'01–18 探索',2:'01–36 合计'}[a]
    contrast=result['counts']
    rows=result['rows']
    totals=result['all']
    text=[f'# {title} · 每一份来访怎样进入结论','',
          '[判据](PLAN.md) · [公开复算](findings.py) · [独立读者](crosscheck.py) · '
          f'[逐项数据](counts{a}.json) · [逐时钟回路](loops{a}.md)','',
          f"共有 {totals['visits']} 次实访，{totals['maxed']} 次达到最高产量，"
          f"{totals['abstentions']} 次放弃。有效预演 {totals['trials']} 次，入口内拒绝 {totals['rejects']} 次。"
          '操作系统报告的启动失败另计。','',
          '## 前一步真实发生了什么','',
          '数字表示出现该事件的种子数，每路每组 18 个。K 保留，D 在同类机会内错排，S 自由错排，B 截断。'
          '“收到”指输入为 1，“新解”指本代选择使新增行满分的动作，“续写”还要求出口仍为 1。'
          '只有第二代的出口真正送给了第三代。第三代之后无人接收。','',
          '| 种子 | 路 | 二代收到 | 二代新解 | 二代续写（主要） | 二代从别处送出 1 | 其中满分 | 三代收到 | 三代新解 | 三代可续写 | 连两次 |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    groups=[('01–18',rows[:18])]
    if a==2:
        groups+=[('19–36',rows[18:]),('合并',rows)]
    for label,group in groups:
        for arm in w.BRANCHES:
            r=study.natural(group,arm)
            x,y=r['second'],r['third']
            require(x['echo']+x['from_outside']<=y['received'],'overcounting')
            values=[label,arm,x['received'],x['picked_new'],x['echo'],x['from_outside'],
                    x['from_outside_max'],y['received'],y['picked_new'],y['echo'],r['twice']]
            text.append('| '+' | '.join(map(str,values))+' |')
    text+=['','## 两条路是否在同一个种子上重现','',
           '| 比较 | 两者都中 | 仅 K | 仅 D | 两者都不中 |','|---|---:|---:|---:|---:|']
    for label,k in (('实际第二代','natural_KD'),('条件 1 探针，重算两个出口','forced_KD')):
        pair=contrast[k]
        text.append(f"| {label} | {pair['both']} | {pair['K']} | {pair['D']} | {pair['neither']} |")
    text+=['','## 真实接力与截断组的同钟比较','',
           '这里列全每一次真实收到条件 1 的位置。点击两栏可以检查原气息、落点和预演。'
           '相同的 B 答卷可能用于多条路，不能当成独立样本。','',
           '| 收到 1 | 当时截断传递的对照 | 同首项 | 同落点 | 同气息 | 选新增行 | 满分且续写 |',
           '|---|---|---|---|---|---|---|']
    for row in rows:
        for k,path in row['paths'].items():
            for r in path:
                if 'cut' in r:
                    p=r['cut']
                    text.append('| '+' | '.join([sample_link(p['id']),sample_link(p['peer'])]+
                      [checkmark(x) for x in (p['same_first'],p['same_landing'],p['same_word'],
                       r['novel'],r['echo'])])+' |')
    text+=['','## 给定 1 后，这个人会怎么做','',
           '每行是一个时钟的一份真实选择。K、D、S 三格是同一动作在三种接线下是否满足续写，'
           '没有再派发三人。“撤去产量”固定此人已经做过的动作，只撤掉入射条件。'
           '另有一位来访者真正面对 0，可查是否停在同处。两项不能混合。','',
           '| 收到 1 | 同钟收到 0 | 选首项 | 新增行 | K | D | S | 撤去产量（最高 256） | 两人同处 |',
           '|---|---|---|---|---|---|---|---:|---|']
    for r in rows:
        q=r['probe']
        p=q['without']
        marks=[q['first'],q['K']['novel']]+[q[k]['echo'] for k in 'KDS']
        text.append('| '+' | '.join([sample_link(q['id']),sample_link(p['peer'])]+
                    [checkmark(x) for x in marks]+[str(q['dose_if_removed']),checkmark(p['same_landing'])])+' |')
    text+=['','## 四路上的首项偏好','',
           '每时钟四位真实第二代。各栏为落点命中人数，允许交叠。最短参照按显示顺序破同长度平局。'
           '末栏按其实际写出的长度单独判。','',
           '| 种子 | 第一项 | 最早 | 最短参照 | 实际最短且最省 |','|---|---:|---:|---:|---:|']
    for c in contrast['preference']['counts']:
        text.append(f"| {c['seed']:02} | {c['first']} | {c['earliest']} | {c['brief']} | {c['actually_brief']} |")
    text+=['','## 从初生就用同一条机械规则','',
           '下表独立模拟到第二代的主要事件数。没有进入真实的来访名册，初生的选择约定见[第 419 条](../fieldnotes/419-how-to-fail.md)。','',
           '| 路 | 总取第一项 | 总取最早 | 总取最短参照 | 真实行为 |','|---|---:|---:|---:|---:|']
    for k,r in contrast['mechanical'].items():
        text.append(f"| {k} | {r['first']} | {r['earliest']} | {r['brief']} | {contrast['branches'][k]['born']} |")
    text+=['','## 每一次失分或放弃','',
           '| 来访 | 实得 | 最高 | 落点 | 气息 |','|---|---:|---:|---:|---|']
    for miss in result['misses']:
        t=miss['landing']
        text.append(f"| {sample_link(miss['id'])} | {miss['value']} | {miss['max']} | "
                    f"{t[0] if t else '—'} | {miss['word'] or '放弃'} |")
    return '\n'.join(text)+'\n'


def ring(v):
    return '→'.join(map(str,[*v,v[0]]))


def loops(a,result):
    lines=['# 每个时钟的七个人能拼出什么回路','',
           '这里的七个点来自同一时钟上七次分别施加的输入。每次只有一位真实来访。按同一接线计算七个出口后，'
           '把出口和下一个人的输入对齐。环只存在于这种拼接中，未安排后代走完它。'
           '“首项”把每个人的选择换为该人自己看到的第一项。','',
           f'[观察口径](../fieldnotes/426-the-cost-of-coming-back.md) · [算法](circuits.py) · [成对对照](events{a}.md)','',
           '| 路 | 非零固定点 | 长环数 | 有长环的钟数 | 长环含 1 | 首项保留的长环 | 七个出口全相同的钟数 | 环集相同的钟数 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,r in result['loops'].items():
        lines.append('| '+' | '.join(map(str,[k]+[r[q] for q in ('nontrivial_fixed','long',
                'any_long','through_one','shared_long','identical','same_cycles')]))+' |')
    lines+=['','出口按输入 0、1、…、6 从左到右排列。“不同选择”链接到没有取首项的本人。'
            '有的动作虽不同，仍可通向同一条件。B 全归零，逐钟行略。','',
            '| 时钟 | 路 | 实际选择的出口 | 用首项的出口 | 实际选择拼出的环 | 首项拼出的环 | 不同选择 |',
            '|---|---|---|---|---|---|---|']
    for r in result['maps']:
        b=r['seed']
        if r['arm']=='B':
            continue
        dif=[sample_link(w.key(4 if b<=18 else 8,b,w.ROLES[e]),str(e)) for e in r['different_actions']]
        lines.append('| '+' | '.join([f'{b:02}',r['arm']]+
            [''.join(map(str,r[k])) for k in ('chosen','mechanical')]+
            ['、'.join(map(ring,r[k])) for k in ('cycles','first_cycles')]+['、'.join(dif) or '—'])+' |')
    return '\n'.join(lines)+'\n'


def produce(a):
    result=study.count(a)
    return {f'events{a}.md':event_table(a,result),f'loops{a}.md':loops(a,result),
            f'counts{a}.json':dump(result)+'\n'}
