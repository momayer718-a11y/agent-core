"""Fixed paired contrasts and public audit tables for the single-founder interventions."""
import sys
from loam import world as main,traces
from loam.report import decimals,exact_p,mean
from loam.surface import require
from . import book,world as w

PARTS={f'group-{i+1}':tuple(range(i*8,i*8+8)) for i in range(3)}
PARTS['all']=tuple(range(24))
COMPARISONS=[('A','T','orientation','两幅图相对位置，A 减 T'),
             ('E','H','found','仅采空减仅收获'),('K','H','found','等量采空减仅收获')]


def line(k):
    return f'[{k}](../live/{k[:2]}/{k[3:]}.md)'


def title(which):
    return '全部 24 份天气' if which=='all' else '第 '+which[-1]+' 组，天气 '+f'{PARTS[which][0]+1:02d} 至 {PARTS[which][-1]+1:02d}'


def exact(z):
    return f"{z['win']} / {z['loss']} / {z['tie']}"


def available(h,which,n=6):
    seeds=PARTS[which]
    h={k:r for k,r in h.items() if r['case']['seed'] in seeds}
    require(len(h)==len(seeds)*n,'incomplete cohort')
    return h,seeds


def identify(r):
    target=w.source()[0]
    c=r['case']
    moved=w.shift(target,c['dx'])
    t=moved if c['arm']=='T' else target
    col='shifted' if c['arm']=='T' else 'original'
    sel=set(r['answer']['picks'])
    fruit=set(r['view']['fruit'])
    tried=any(book.detect(a['expr'],t,a['picks'])['found'] for a in r['tests'])
    inside=t-fruit
    outside=traces.CELLS-t-fruit
    return dict(f=int(r['original']['found']),g=int(r['shifted']['found']),
                full=int(r[col]['full']),part=int(r[col]['part']),found=r[col]['found'],
                n=r['answer']['n'],dry=len(sel-fruit),literal=int(r['literal']),
                tried=int(tried),dropped=int(tried and not r[col]['found']),
                inside=len(inside&sel),i=len(inside),outside=len(outside&sel),o=len(outside),
                blank=traces.empty_contrast(t,sel,fruit)[0],
                hit=int(fruit<=sel),tag=c['arm'],condition=(c['model'],c['cost']))


def totals(d):
    keys=['f','g','full','part','found','tried','dropped','literal','n','dry','inside','i','outside','o','hit']
    return dict({v:sum(r[v] for r in d) for v in keys},blank=mean(r['blank'] for r in d))


def summary(h,which):
    h,seeds=available(h,which)
    n=len(seeds)
    complete=which=='all'
    outcomes={k:identify(r) for k,r in h.items()}
    lines=[f'# 22 号的六个世界 · {title(which)}','',
           f'{len(h)} 位实访者，{n} 份不同的降雨。它们都来自同一个首代，不能按 {n} 个不同发明解释。','',
           '[事前方案](../PLAN.md) · [所有程序](../live/README.md) · [复算](../report.py)','',
           '## 同一条斜纹的两种位置','',
           'A 的参照是原来的斜纹 F，T 的参照是水平平移后的斜纹 G。另四路均以 F 为参照，包括无定向保留的 S。有效片段要求替换后实际改变最终选择，仅记整图不匹配时的子式。F 和 G 两列都包括整图或有效片段，因此一份记录也可能占两列。','',
           '| 路 | 份数 | 参照整图 | 仅参照片段 | F 出现 | G 出现 | 首代文字 | 试过参照 | 试过却未用 | 采齐 | 平均采到 | 平均空采 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    groups={a:[outcomes[w.key(s,a)] for s in seeds] for a in w.ARMS}
    for a in w.ARMS:
        z=totals(groups[a])
        fields=[a+' '+w.LABEL[a],n]+[z[i] for i in ('full','part','f','g','literal','tried','dropped','hit')]+[f"{z['n']/n:.2f}",f"{z['dry']/n:.2f}"]
        lines.append('| '+' | '.join(map(str,fields))+' |')
    lines+=['','## 三项事前比较','',
            'A、T 对每一位取“F 出现减 G 出现”，再做 A 减 T。若只在 A 写出 F，差也会偏向 A，必须另查 T 是否真的写出 G。其余两项只看 F。','',
            '| 比较 | 配对数 | 胜 / 负 / 平 | 均差 | 双侧 p |',
            '|---|---:|---:|---:|---:|']
    tests=[]
    for x,y,field,tag in COMPARISONS:
        z=book.pair(h,x,y,field)
        require(z['n']==n,'unpaired')
        tests.append({j:v-u for j,v,u in z['values']})
        lines.append(f"| {tag} | {n} | {exact(z)} | {decimals(z['mean'])} | {exact_p(z['p']) if complete else '分组不检验'} |")
    aligned=[(outcomes[w.key(s,'A')]['found'],outcomes[w.key(s,'T')]['found']) for s in seeds]
    lines+=['',f'同一天气两边各自找对位置 {aligned.count((1,1))} 次，仅 A 找对 {aligned.count((1,0))} 次，仅 T 找对 {aligned.count((0,1))} 次，两边都没有 {aligned.count((0,0))} 次。',
            '按事前方案每项门槛为 0.05/3，无非平手时没有可检验的方向。' if complete else '只作阶段记录，全 24 对齐备时再检验。','',
            '## 当时没有长果的位置','',
            '| 路 | 参照内空格选中 / 可选 | 参照外空格选中 / 可选 | 先按每张盘算比例差再平均 |',
            '|---|---:|---:|---:|']
    for a in w.ARMS:
        z=totals(groups[a])
        lines.append(f"| {a} | {z['inside']} / {z['i']} | {z['outside']} / {z['o']} | {decimals(z['blank'])} |")
    lines+=['','H 和 K 的背景相同，但六个来自旧选区的位置分布不同。E 的提示多，也不能把数量优势直接归为对错误的偏好。','',
            '## 按型号和计价拆开','',
            '分子为各自参照整图或有效片段出现的次数。分母为该子组每一路的访问数。各小组不另做显著性检验。','',
            '| 分组 | 分母 | A | T | H | E | K | S |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for j,value in [(0,m) for m in main.MODELS]+[(1,0),(1,1)]:
        tag=value if j==0 else '每次空采扣 '+str(value)+' 分'
        group=[s for s in seeds if w.condition(s)[j]==value]
        row=[sum(outcomes[w.key(s,a)]['found'] for s in group) for a in w.ARMS]
        lines.append(f'| {tag} | {len(group)} | '+' | '.join(map(str,row))+' |')
    lines+=['','## 每份天气的配对差','',
            '| 天气 | 型号 | 空采扣分 | 平移 | 位置差 | E−H | K−H | 各路访问 |',
            '|---|---|---:|---:|---:|---:|---:|---|']
    for s in seeds:
        m,c,dx=w.condition(s)
        fields=[f'{s+1:02d}',m,c,dx]+[t[s+1] for t in tests]+[' · '.join(line(w.key(s,a)) for a in w.ARMS)]
        lines.append('| '+' | '.join(map(str,fields))+' |')
    lines+=['',f'运行 `python3 -B -m canopy.report {which}` 可重算本页。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
