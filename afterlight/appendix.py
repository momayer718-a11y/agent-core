"""Trace every supplementary comparison to the separately released visit pages."""


def link(k,t):
    return '['+str(t if t is not None else '放弃')+'](visits/'+k+'.md)'


def prism(d):
    s=d['summary']
    prob=s['rearranged']
    lines=['# 只动三个位置','',
           '[预先登记](PLAN.md) · [所有真实选择](visits/README.md) · [复算数据](counts.json)','',
           '每个时钟有同一型号的三位不同来访者。指定的三个位置有同一份七种收获记录。'
           '单看当前任务，挑哪一个都一样。K、D、— 分别表示指定三项中，只能在 K 下续写、'
           '只能在 D 下续写、两边都不能续写的那一项。标签只对观察者显示。','',
           f"54 次来访中 {s['maximum']} 次得满分，{s['matched']} 次到达第一项。"
           f"18 个时钟中，{s['complete']} 个三人都到了不同的第一项，"
           f"{s['same']} 个三人停在同一时刻。放弃不计作相同落点。",'',
           '| 指定项 | 排第一时选中（18 次） | 在别处时选中（36 次） | 钟内首位率高 | 相同 | 低 |',
           '|---|---:|---:|---:|---:|---:|']
    for k in 'KD-':
        v=s['targets'][k]
        lines.append(f"| {k} | {v['first']} | {v['elsewhere']} | {v['higher']} | {v['flat']} | {v['lower']} |")
    lines+=['','钟内比较用一次首位和两次非首位各自的命中比例。选择另一个新增行不算选中指定时刻。','',
            '| 排在第一 | 选 K | 选 D | 选 — | 选其他或空白 |','|---|---:|---:|---:|---:|']
    for k in 'KD-':
        v=s['table'][k]
        lines.append(f"| {k} | {v['K']} | {v['D']} | {v['-']} | {v['other']} |")
    lines+=['',f"放宽到任一新增行，按 K 能再造条件的选择共有 {s['echo']['K']} 份，"
            f"按 D 有 {s['echo']['D']} 份。没有真实后人接收。",'',
            '## 每个人眼前的第一项和实际落点','',
            '格内为首项所属类别、首项时刻和实际落点，链接打开原始来访。','',
            '| 时钟 | 顺序 J | 顺序 L | 顺序 M | 首项命中 |','|---|---|---|---|---:|']
    for g in d['triplets']:
        cols=[c['first_role']+' '+str(c['first'])+' → '+link(c['id'],c['t']) for c in g['choices']]
        lines.append('| '+' | '.join([str(g['seed']),*cols,str(g['hits'])])+' |')
    lines+=['','## 一个有条件的参照','',
            f"固定每组三人的实际落点，轮换三个首位标签的全部排列。总共有 {prob['permutations']:,} 种。"
            f"命中不少于 {prob['matches']} 次的有 {prob['at_least']:,} 种，比例为 {prob['fraction']}。"
            '只有假定同钟三人的标签可互换才可以使用这个参照。名册按固定种子排好，'
            '可能有时间漂移和同一模型的共同偏好。这里没有取得独立训练的 54 个模型。']
    return '\n'.join(lines)+'\n'


def relay(d):
    lines=['# 真正有人接收以后','',
       '[事前预测](PLAN.md) · [真实来访](visits/README.md) · [逐项结果](counts.json)','',
       '初代由主持人统一给定条件 1。连续成功要求初代和第二代都选中新增的满分行，'
       '两个出口各为 1，并已分别由第二代和第三代接收。每一位初代的两套接线共享同一动作。'
       'K 和 P 保留关系，D 和 Q 等机会打乱。P、Q 仅在第二代将首项移到末尾。','',
       '| 接线与分母 | 时钟 | 两边成功 | 仅原序 | 仅移位 | 都不中 | 两边都取各自首项 | 都满分但后果不同 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|']
    comparison=[(k+label,d['arms'][k][scope]) for k in 'KD'
                for scope,label in [('all',' 全部'),('eligible',' 初代已续写')]]
    comparison.append(('首步成功合并',d['eligible']))
    for title,q in comparison:
        v=q['twice']
        lines.append('| '+' | '.join(map(str,[title,q['n'],v['both'],v['keep'],v['rotate'],v['neither'],
            q['follow_both'],q['equal_peak_different_outputs']]))+' |')
    decision='通过' if d['prediction'] else '未通过'
    q=d['eligible']
    lines+=['','初代能在 K、D 下续写的位置不相交。合并首步成功的时钟不会重复计数。'
            '表格里每种接线的两行有重叠，不能相加。','',
            f"事前的方向预测**{decision}**。要求首步有机会，且只在原序连续成功的时钟多于只在移位成功的时钟。"
            '一个时钟可能两种显示都续写。两次都成功不贡献方向。','',
            '## 一项最简单的解释','',
            '真有人交付一个条件以后，若第二代永远取第一项，合并的机会中会有 '
            f"{q['predicted']['both']} 个两边都中、{q['predicted']['keep']} 个只在原序中、"
            f"{q['predicted']['rotate']} 个只在移位中、{q['predicted']['neither']} 个都不中。"
            '下表进一步将初代也换成每次都取首项的机械规则。这些数没有算入真实来访。','',
            '| 规则 | K | P | D | Q |','|---|---:|---:|---:|---:|',
            '| 初代和第二代均取首项时的连续成功 | '+
            ' | '.join(str(d['arms'][k]['from_first'][t]) for k,t in zip('KKDD','KPDQ',strict=True))+' |','',
            '## 每一份交接','',
            '初代列链接到最初选择。第二代两列分别给出落点与实际产量。'
            '末代两列是收到的条件，链接指向真实收件人。只在达到两步连续成功时打勾。'
            '末代之后没有接收者。','',
            '| 时钟与规则 | 初代落点页 | 二代收到 | 原序落点 / 收入 | 移位落点 / 收入 | 原序末代收到 | 移位末代收到 | 续写原序 / 移位 |',
            '|---|---|---:|---|---|---|---|---|']
    for r in d['rows']:
        x,y=r['keep'],r['rotate']
        lines.append('| '+' | '.join([str(r['seed'])+' '+r['branch'],link(r['root'],r['root']),
          str(r['root_out']),*[link(z['id'],z['t'])+' / '+str(z['value']) for z in (x,y)],
          *[link(z['child'],z['output']) for z in (x,y)],' / '.join('✓' if z['twice'] else '—' for z in (x,y))])+' |')
    return '\n'.join(lines)+'\n'
