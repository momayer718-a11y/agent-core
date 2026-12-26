"""Public tables. Conventions are fixed in PLAN.md. Additional diagnostics are labelled."""
from . import metrics as m, common

ROUTES = dict(inner='只保留内圈',own='两侧取回各自的旧外圈',swap='交换旧外圈',
              outer='只保留旧外圈',blank='全清空，同盘两人',barren='只保留内圈，外圈无果')
STATUS = dict(direct='同',reverse='反',neither='·',indistinct='无')
WAVES = ('首次扩大','缩回第一代','缩回第二代','缩回第三代')


def signed(x):
    return f'{x:+g}' if x else '0'


def row(*values):
    return '| '+' | '.join(map(str,values))+' |'


def heading(*names):
    return [row(*names),row('---',*(['---:']*(len(names)-1)))]


def link(z):
    return f'[{z}](live/{z}.md)'


def comparison(report):
    out = ['# 再次扩大后的全部成对结果','',
           '[事前规则](PLAN.md) · [盘面预先重建](REENTRY.md) · [逐格关系](RELATION.md) · [逐次封存](live/README.md)','',
           '每条路线先写 A 侧、再写 B 侧。空白对照固定用 00、00r。'
           '“方向”统一为后者减前者。单侧分值是最后两行的数量减去第 10、11 行的数量。'
           '果子和开格分别计算。换果为一边独有的果子数，其他差异为逐格不同数。'
           '“空格差”只数双方当时都没有果子的位置。','',
           '“达标”要求方向和第一次实际来访者同号且非零，绝对值严格超过同地块空白对照的差。'
           '“原”“首”分别比对最初两段程序与第一批新人的成对开关，“全”“外”分别查全盘或外圈。'
           '同为精确同向复现，反为精确反向，· 为没有复现，无为对照本身没有分开。','',
           '## 主线、干预与同盘波动','',
           *heading('地块','第一批','主线','各自取回','交换','只取外圈','全清空','外圈无果','主线达标','无果达标')]
    blocks = report['blocks']
    for z in blocks:
        c = z['contrasts']
        out.append(row(z['block'],signed(z['stages'][0]['action']['d']),
            *(signed(c[label]['action']['d']) for label in m.PAIRS),
            *('是' if c[k]['alignment']['beyond'] else '否' for k in ('inner','barren'))))
    for label,title in ROUTES.items():
        out += ['',f"## {title} · {' 与 '.join(m.PAIRS[label])}",'',
                *heading('访问','换果','果方向','A 开格方向','B 开格方向','动作方向',
                         '全差','外差','空格差','采中','原全','原外','首全','首外')]
        for z in blocks:
            v = z['contrasts'][label]
            a,b = v['ids']
            names = link(a)+(' 合并' if a==b else ' / '+link(b))
            y = v['action']
            out.append(row(names,v['moved'],signed(v['fruit']['d']),signed(y['a']),signed(y['b']),
                  signed(y['d']),y['diff'],y['outer'],v['dry'],' / '.join(map(str,v['caught'])),
                  *(STATUS[v['matches'][ref][zone]] for ref in ('founders','first') for zone in m.SHAPES)))
    out += ['','## 交换时怎样定位来源','',
            '换内圈为 (BA + BB − AA − AB) / 2。换外圈为 (AB + BB − AA − BA) / 2。'
            '交互为 AA + BB − AB − BA。每次都把另一个部位固定，再比较两种来源。'
            '果子是同一雨序下的地面结果。动作包含不同人的选择波动。','',
            *heading('地块','换内圈 · 果','换外圈 · 果','交互 · 果','换内圈 · 开','换外圈 · 开','交互 · 开')]
    for z in blocks:
        out.append(row(z['block'],*(signed(z['factorial'][fn][k]) for fn in ('fruit','action')
                                    for k in ('inner','outer','interaction'))))
    out += ['','## 同一块地固定另一部位时的两个差','',
            '依次为 BA−AA、BB−AB、AB−AA、BB−BA。平均值为零也可能是两个条件下方向相反。','',
            *heading('地块','内差 A · 果','内差 B · 果','外差 A · 果','外差 B · 果',
                     '内差 A · 开','内差 B · 开','外差 A · 开','外差 B · 开')]
    for z in blocks:
        out.append(row(z['block'],*(signed(z['factorial'][fn][k]) for fn in ('fruit','action')
                          for k in ('inner_at_A','inner_at_B','outer_at_A','outer_at_B'))))
    out += ['','涉及同盘合并的记录不能当成独立重复。两位清空对照始终独立，'
            '这一次采到的同盘差异不足以估计完整的噪声分布。','']
    return '\n'.join(out)


def trajectory(report):
    out = ['# 交接前后逐地读数','',
           '[实访记录](live/README.md) · [事前约定](PLAN.md) · [临界开关](../../fieldnotes/113-minimal.md)','',
           '每一代前两列对应两个真实访客的记录。开格差逐格计，共空差只数双方均无果的格。'
           '换果数只数一边独有的颗数。离线外推在超量时只留原始读数，绝不当作可用的复现。'
           '各阶段都只读自己的两张小盘。再次扩大只沿 A0、B0 主线计算。','']
    for j,name in enumerate(WAVES):
        out += [f'## {name}','',
                *heading('访问','换果','采中','动作差','内圈差','共同空格差','内圈共同空格差',
                         '外圈方向','十四行状态','各自恰好翻转','下代换果')]
        for b in report['blocks']:
            s=b['stages'][j]
            title=' / '.join(map(link,s['ids']))
            if j:
                e=s['extension']
                direction='无' if e['raw'] is None else signed(e['raw']['d'])
                status=' / '.join(e['status'])
            else:
                direction=signed(s['action']['d'])
                status='实访'
            opposite='、'.join(t for t,k in zip('AB',s['complement'],strict=True) if k) or '无'
            out.append(row(title,s['moved'],' / '.join(map(str,s['caught'])),s['action']['diff'],
                           s['action']['inner'],s['dry'],s['dry_inner'],direction,status,
                           opposite,s['next_moved']))
        out += ['','### 离线只改交给下一代的地面','',
                '先按实际动作算一遍。依次清除双方无果的单侧差异、只保留这部分差异和共同开关、'
                '各自只留下真正采中的格。末两列是最少保留、最少清掉多少个单侧开关。'
                '同盘比例指同一时点换用均匀乱序的理论概率，非重新发放的样本。','',
                *heading('地块','实际换果','消去空差','只留空差','只留命中','换雨同盘概率','重放须留','合流须清')]
        for b in report['blocks']:
            s=b['stages'][j]['transmission']
            v=s['variations']
            q=s['cutoff']
            z=s['minimal']
            out.append(row(b['block'],*(v[k]['moved'] for k in ('actual','clear_dry','clear_other','own_hits_only')),
                    f"{q['p_same_numerator']/q['p_same_denominator']:.4g}",
                    len(z['keep_for_A'])+len(z['keep_for_B']),len(z['clear_to_merge'])))
        out.append('')
    out += ['## 合流和重新分开','',
            '“内圈相同”记录第一次两人交回完全相同的 100 格。“同盘”记录主线第一次两人的输入完全相同。'
            '若没有发生就记为无。这里只问真实交接，离线外推不延续。','',
            *heading('地块','内圈相同','同盘')]
    out.extend(row(z['block'],z['first_equal_core'] or '无',z['first_equal_view'] or '无')
               for z in report['blocks'])
    out += ['','## 十行的终局，放到十四行还剩什么','',
            '这里只对已封存的程序重新求值。即使扩张后开格数超过 70，也列出它会开多少格。'
            '“等于旧五行”只比十行，“十四行等于”要求程序可用且全盘一致。','',
            *heading('访问','状态','十行开格','新增开格','新增方向','等于旧五行','十四行等于')]
    info=report['extension']
    for k,z in info['visits'].items():
        out.append(row(link(k),z['mode'],z['inner'],len(z['outer']) if z['outer'] is not None else '无',
                       signed(z['s']) if z['s'] is not None else '无','是' if z['equals_common_seed'] else '否',
                       z['full_seed'] or '无'))
    twins=info['identical_small_pairs']
    out += ['','## 十行完全相同的不同访客','',
            f"共有 {len(twins)} 对。这些组合可能共享访客，不能把它们当成独立试验。"
            f"两条外推均可用 {sum(t['feasible'] for t in twins)} 对，"
            f"其中新增四行不同 {sum(t['split'] for t in twins)} 对。",'',
            *heading('组合','同地','同代','文字不同','都可用','合法外推分歧')]
    for pair in twins:
        out.append(row(' / '.join(map(link,pair['ids'])),*('是' if pair[k] else '否' for k in
                       ('same_block','same_stage','different_text','feasible','split'))))
    return '\n'.join(out+[''])


def rows_report(h):
    report=common.report(h)
    out=['# 遮住分支名，能读出共同起点吗','',
         '阅读[提出问题的时点](../../fieldnotes/117-common.md)。这是对前三代的事后观察，第四代当时已部分可见。'
         '第五代在发放前约定了比较。该方法仍须知道地块、代次和位置坐标。','',
         '十行任选五行的 252 个候选中，一个候选的分数为落在这五行的数量减去其余五行的数量。'
         '因耗竭使方向轮换，奇数代取反，偶数代不变。共同起点是第 0、1、3、6、7 行。'
         '果子和动作分开。以下先给各地两个逻辑位置同样权重，再去除重复访客复算。'
         '名次从 1 起算，得分比它高的候选数加一。并列含自己。逐地移除列为依次删掉一块地，余下七块时旧式仍唯一第一的次数。','']
    for k,title in [('fruit','只看果子'),('action','只看实开')]:
        out+=['## '+title,'',
              *heading('阶段或路线','左侧','右侧','总值','名次','并列','独立访客','去重名次','去重并列',
                       '逐地移除','右侧较高','同值')]
        for stage,z in report.items():
            q=z[k]
            p,u=q['pooled'],q['unique']
            a,b=q['per_side']
            label=WAVES[int(stage)-1] if stage.isdigit() else ' / '.join(m.PAIRS[stage])
            out.append(row(label,a['net'],b['net'],p['net'],p['rank'],p['tied'],u['n'],u['rank'],u['tied'],
                sum(v==[1,1] for v in q['leave_one_block_out']),q['b_greater'],q['b_equal']))
        out+=['',*heading('阶段或路线','第 0 行','1','2','3','4','5','6','7','8','9','例示一个最高分组合')]
        for stage,z in report.items():
            p=z[k]['pooled']
            label=WAVES[int(stage)-1] if stage.isdigit() else ' / '.join(m.PAIRS[stage])
            out.append(row(label,*p['scores_by_row'],'、'.join(map(str,p['winners'][0]))))
        out.append('')
    out += ['## 每一块的分数','',
            '单元格逐地列左侧 / 右侧。前四代为 A / B。第五代按路线。'
            '对同一块地的两个不同人，出现同样盘面仍可能给出不同结果。00 / 00r 没有两种不同的前史。','',
            *heading('阶段或路线','对象',*map(str,range(1,9)))]
    for stage,z in report.items():
        label=WAVES[int(stage)-1] if stage.isdigit() else ' / '.join(m.PAIRS[stage])
        for k,what in (('fruit','果子'),('action','开格')):
            out.append(row(label,what,*(f'{x} / {y}' for x,y in z[k]['by_block'])))
    out+=['','该排名只涉及横向五行的家族。旧的相同部分在排名中靠前，不代表旧的分歧恢复。'
          '每条路线只在本行去重，不同行可能共用来访者。','']
    return '\n'.join(out)


def calibration(h):
    from . import cut, verify
    r=verify.audit(h)
    plan=verify.spec()
    out=['# 同盘之下，每一对新人能留下多大差异','',
         '前两列始终为彼此独立的 00、00r。每对看到同一张盘，连历史开关都已经清空。'
         '型号、分数上限、表达式语言一致。外圈 N 是事先约定的有方向差。'
         '全差、内差、外差是实际不一致的格数。共同空位指两边盘上均没有果子却选得不同。','',
         *heading('两位来访者','得分','全差','内差','外差','共同空位','N')]
    diagnostics=[]
    for b in range(1,9):
        a,z=(r[b,5,t] for t in ('00','00r'))
        p=m.pair((a,z))
        y=p['action']
        out.append(row(' / '.join(map(link,p['ids'])),' / '.join(map(str,p['caught'])),y['diff'],
                       y['inner'],y['outer'],p['dry'],signed(y['d'])))
        rain=plan['orders'][f'{b}-2']
        x,q=m.mask(a)&m.SMALL,m.mask(z)&m.SMALL
        result=cut.transition(rain,x,q)
        p_same=result['p_same_numerator']/result['p_same_denominator']
        diagnostics.append(row(b,len(x),len(q),result['available_both'],result['available_either'],
                               f'{p_same:.7g}',result['moved']))
    out+=['','## 只在观察端重放一步','',
          '从[第一对同盘](../../fieldnotes/127-no-past.md)得到这个问题。只取这两人的内圈动作，不读外圈。'
          '表中先列两侧各自的开格数。I、U 为双方都能结果和至少一侧能结果的格数。'
          '同盘概率是假设均匀乱序时，组合数(I,18) 除以组合数(U,18)。最后一列只复用本块第二代的既定雨序重算。'
          '本次仍在第五代停止，没人进入这次离线假想的盘面。','',
          *heading('地块','00 内开','00r 内开','I','U','均匀乱序同盘概率','旧雨换果'),
          *diagnostics,'','一块地只取一对。这里给不出每一种盘面的随机程度。'
          '先有可持续的物理差异，不足以证实某一种旧差异会按照原样延续。','']
    return '\n'.join(out)
