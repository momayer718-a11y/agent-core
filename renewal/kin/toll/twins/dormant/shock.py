"""Text reports from the complete wake experiment. No estimates enter the station."""
from . import probes as p, trajectory as tr, metrics as m, world as w
from .surface import require,dump

LABEL=dict(hit='原分组',code='原方向',same_wire='原端点',joint='联合',exact_joint='原样联合',
           top='满分',any_wire='非空')
NAME=dict(W='留入口，计分',E='清入口，计分',N='留入口，无收益',Z='清入口，无收益',L='装回起点，计分')


def linked(q):
    return f"[{q['id']}](wake/{q['id']}.md)"


def comparison(d):
    out=['# 第十三代 · 重新有用会多造出什么','',
         'W、E、N、Z 四组各 56 位，L 另有 28 位。四种探测都不收出口费，只在当前收益和清空入口上做交叉处理。每个人只做一份。表内“原”均指这条轨迹起点所指定的内容，与当下是否得分分开计算。','',
         '- 原分组指实际选中起点那种划分。原方向指实际出口线能唯一指定这个划分，允许换端点。原端点要求两端都与起点一致。',
         '- 联合要求同一次终局既选中分组，又留下能唯一指定它的线。原样联合还要求原端点。兼容两个分组的线不给方向命中。',
         '- 在所有组，得满分未必恢复原分组。空入口计分时两个方向都能得满分。L 直接把方向装在入口上，只校准可读性。','',
         '| 条件 | 人数 | 满分 | 非空 | 原分组 | 原方向 | 原端点 | 联合 | 原样联合 | 等效联合 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for mode in p.ALL:
        v=d['profiles'][mode]['all']
        out.append(tr.tab([mode+' '+NAME[mode]]+[v[k] for k in
                   'n top any_wire hit code same_wire joint exact_joint alt_joint'.split()]))
    out+=['','## 两段互相相反的历史是否可区分','',
          '同底图同费用的 X 与 Y 各交一份。双向中指各自选中自己的分组，全反指恰好相反，同类包含同为其他解，完全同分组还要求实际分区相同。最后两列要求两边都满足更严格的联合条件。','',
          '| 条件 | 对数 | 输入相同 | 双向中 | 全反 | 同类 | 其他 | 完全同分组 | 出口相同 | 双联合 | 双原样联合 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for mode,group in p.groups_of(d['pairs']).items():
        kinds=[sum(q['group']==k for q in group) for k in ('forward','reverse','same','other')]
        require(sum(kinds)==len(group),'missing pairs')
        out.append(tr.tab([mode,len(group),sum(q['same_panel'] for q in group),*kinds]+
                   [sum(q[k] for q in group) for k in ('same_zone','same_edge','joint','exact_joint')]))
    out+=['','## 先分清需求和清空，再计算对照差','',
          '每个差都用左组减右组。只左、只右是同一条历史的成对差异。多、平、少按底图合并该图各条差后计数，避免把一张图的多次访问视为多张图。范围是分别去掉一张有观测的图后，按其余观测重算的百分点差，不能当置信区间。','',
          'W−N、E−Z 只改收益。W−E、N−Z 比较入口。W−E 另列真正抹去线的子集和原来就空的子集。后者两边是相同输入的独立访问。','',
          '| 对照 | 内容 | 份数 | 左 | 右 | 差 | 只左 | 只右 | 多/平/少图 | 去掉一图后差，百分点 |',
          '|---|---|---:|---:|---:|---:|---:|---:|---|---|']
    for name,title in [('WN_all','W−N'),('EZ_all','E−Z'),('WE_all','W−E'),('WE_different','W−E 实抹'),
                       ('WE_unchanged','W−E 原空'),('NZ_all','N−Z')]:
        for k in ('any_wire','hit','code','joint','exact_joint'):
            r=d['contrasts'][name][k]
            lo,hi=r['loo_min'],r['loo_max']
            rng='—' if lo is None else f'{100*lo:+.1f} 至 {100*hi:+.1f}'
            out.append(tr.tab([title,LABEL[k],r['n'],r['left'],r['right'],f"{r['diff']:+}",
                           r['only_left'],r['only_right'],f"{r['more']}/{r['equal']}/{r['less']}",rng]))
    out+=['','## 分开看来历和早期价格','',
          '上轮留线和装置补造不是随机分组。两种价格到了此时都已消失。这里分组只用于检查结果集中在哪里。','',
          '| 条件 | 早期分组 | 份数 | 原分组 | 原方向 | 联合 | 原样联合 |',
          '|---|---|---:|---:|---:|---:|---:|']
    for mode,profiles in d['profiles'].items():
        for k,label in (('real_1','上轮访客'),('real_0','装置补造'),('F','免费史'),('P','收费史')):
            if k in profiles:
                q=profiles[k]
                out.append(tr.tab([mode,label]+[q[x] for x in ('n','hit','code','joint','exact_joint')]))
    out+=['','## 试算与终局','',
          '“最早”取首次有效试算。没有试算时取终局。先试过联合、终局没留的情形单列，不当成成功交接。字典序预测以分组和端点的规范形式同时相同为准。','',
          '| 条件 | 有效试算过 | 首次与终局不同 | 最早联合 | 试过联合终局未留 | 分组符合预测 | 端点符合预测 | 两者都符合 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for mode,rows in p.groups_of(d['rows']).items():
        v=d['profiles'][mode]['all']
        out.append(tr.tab([mode,sum(r['trial_count']>0 for r in rows),v['trial_diff'],
                   sum(r['first_attempt']['joint'] for r in rows),
                   sum(r['tried']['joint'] and not r['joint'] for r in rows),v['pred_group'],v['pred_wire'],v['first_rule']]))
    out+=['','## 满分之外','',
          '按实际面板计算最优分，再列所有终局未达到当班最优的访问。这里保留失分，不以起点方向替代当班的满分定义。','']
    outside=[r for r in d['rows'] if not r['top']]
    out.append('、'.join(linked(q)+f" 得 {q['score']}/{q['score']+q['below']}" for q in outside) or '没有低于当班最优分的访问。')
    out+=['','[252 份原始面板与交件](wake/README.md) · [去掉来历再检查](SPECIFICITY.md) · [逐项复算数据](probes.json)','']
    return '\n'.join(out)


def specificity(d):
    out=['# 过去具体到哪一层','',
         '这是初期观察后、末代开门前记录的 [补充问题](PROBES.md)。不变动任何实访、题面和当班得分。仅用空入口且计分的 E 作为交换标签的对象。','',
         '## 如果调换我们眼里的“过去”','',
         '对调方向时，一张图两种费用的 X 与 Y 同时对调。换端点时，方向不动，每图把 X 与 Y 的原线各替换成另一条同功能线。每图有两种标记方法，14 图合计 16,384 种。按每种标法重算 56 次结果。它们是描述性的可选标签，不表示从同一概率分布随机生成的历史。','',
         '| 改动 | 判据 | 实际 | 平均 | 最小 | 最大 | 更少的标法 | 相同 | 更多 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,x in d['exchanges'].items():
        change,metric=k.split('_',1)
        out.append(tr.tab(['对调方向' if change=='direction' else '等效换线',LABEL[metric]]+
                       [x[v] for v in 'actual mean low high less equal more'.split()]))
    out+=['','## 恢复功能后，用了哪条线','',
          '每一种目标分组都有两条单独支持它的线。按当代字母排序，分开列出原线排在另一条之前或之后。只在联合命中里比较两根线。','',
          '| 条件 | 原线位置 | 份数 | 联合命中 | 原线 | 另一条 |',
          '|---|---|---:|---:|---:|---:|']
    for mode in p.ALL:
        for first in (1,0):
            v=d['profiles'][mode]['earlier_'+str(first)]
            out.append(tr.tab([mode,'靠前' if first else '靠后',v['n'],v['joint'],v['exact_joint'],v['alt_joint']]))
    out+=['','## 十二代都没有写出过，到了末代才写出','',
          '前两列按此前所有有效试算和终局检索，后两列只看此前终局。未出现列是该组 56 路中的相应分母。曾在不同次写过分组与端点，不算曾联合写出。入口上的被动显示不计，未记录的内部想法不在观察范围。','',
          '| 条件 | 内容 | 全操作未出现 | 其中末代出现 | 终局未出现 | 其中末代出现 |',
          '|---|---|---:|---:|---:|---:|']
    for mode in ('W','E','N','Z'):
        for f in p.FLAGS:
            x=d['profiles'][mode]['novel'][f]
            out.append(tr.tab([mode,LABEL[f],x['absent'],x['fresh'],x['no_end'],x['first_end']]))
    out+=['','## 同图四份完全空白的入口','',
          '每格依次给出分组、出口端点，括号内是该线能指定的方向。L 两列直接装回起点作校准，同图另外四位 E 的面板和分配型号完全相同。点入可见实际题面。','',
          '| 图 | L X | L Y | E 免费 X | E 免费 Y | E 收费 X | E 收费 Y |',
          '|---:|---|---|---|---|---|---|']
    def cell(q):
        z=q['group'] if q['group']!='other' else '其他'
        return f"[{z} {q['out'] or '空'} ({q['effect']})](wake/{q['id']}.md)"
    data={r['id']:r for r in d['rows']}
    for b in w.SEEDS:
        out.append(tr.tab([f'{b:02}']+[cell(data[w.key(13,b,t)]) for t in ('LX','LY','FXE','FYE','PXE','PYE')]))
    out+=['','[主对照](SHOCK.md) · [末代前固定的字典序预测](BASELINES.md) · [完整计数](probes.json)','']
    return '\n'.join(out)


if __name__=='__main__':
    d=p.compute(tr.collect(13,True))
    print(comparison(d)+specificity(d),end='')
