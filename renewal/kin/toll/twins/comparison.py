"""Two independently witnessed histories can be compatible with exactly one panel."""
from itertools import product
from collections import Counter
import sys
from . import pages, readout as rd, world as w, symmetry, prediction as pr
from .surface import dump, require

COLLISIONS=range(19,24)


def entry(b,arm,rows):
    x,j=w.row(b)['old'],w.row(b)['different']
    a=rows[w.key(b,'R'+arm)]
    c=rows[w.key(b,'M'+arm)]
    require(a['best']==c['best'] and x in a['best'] and j in a['best'] and
            len(a['best'])==(6 if arm=='I' else 12),'set of alternatives')
    require(x not in w.row(b)['also'] and j not in w.row(b)['original'],'inadmissible histories')
    u,v=a['zone'],c['zone']
    return dict(seed=b,arm=arm,r=a['id'],m=c['id'],x=x,j=j,zr=u,zm=v,
                both_own=u==x and v==j,both_cross=u==j and v==x,
                same=u is not None and u==v,neither=u not in (x,j) and v not in (x,j),
                own=int(u==x)+int(v==j),cross=int(u==j)+int(v==x),
                same_state=a['post']==c['post'],wire_r=a['edge'],wire_m=c['edge'],
                lex=a['lex'],early=int(a['lex_hit'])+int(c['lex_hit']),n_best=len(a['best']),
                top=int(a['top'])+int(c['top']),restored=int(a['restored'])+int(c['restored']))


def flips(pairs):
    # One hidden interchange per seed. All four arms of that seed move as a block.
    per_seed=[sum(r['own']-r['cross'] for r in pairs if r['seed']==b) for b in COLLISIONS]
    scores=[sum(a*b for a,b in zip(per_seed,s,strict=True)) for s in product((-1,1),repeat=5)]
    return dict(gaps=per_seed,actual=sum(per_seed),maximum=max(scores),minimum=min(scores),
                histogram=sorted([k,v] for k,v in Counter(scores).items()))


def summary(pairs):
    fields=('both_own','both_cross','same','neither','own','cross','early','same_state','top','restored')
    return dict(n=len(pairs),**{k:sum(r[k] for r in pairs) for k in fields})


def gather(h):
    rows={k:rd.describe(k,v) for k,v in h.items() if v['case']['seed']>18}
    require(len(rows)==48,'extra rows')
    for k,r in rows.items():
        b=r['seed']
        require(r['lex']==w.decode(b,1,pr.guess(h[k]['view'])['word']),'name baseline')
    pairs=[entry(b,arm,rows) for b in COLLISIONS for arm in w.EXTRA]
    groups={l:summary([v for v in pairs if v['arm'] in l]) for l in (*w.EXTRA,w.EXTRA)}
    row=w.row(24)
    old,earlier=row['old'],row['original'][0]
    witness=[dict(id=k,arm=r['arm'],side=r['side'],z=r['zone'],score=r['score'],top=r['top'],
                  last=r['zone']==old,earlier=r['zone']==earlier,restored=r['restored'],
                  tested_past=any(t['zone']==earlier for t in r['attempts']),edge=r['edge'],
                  both=r['restored'] and r['zone']==old)
             for k,r in sorted(rows.items()) if r['seed']==24]
    require(all(r['best']==[old] for r in rows.values() if r['seed']==24),'not a unique witness')
    return dict(pairs=pairs,witness=witness,groups=groups,exchange=flips(pairs))


def link(k):
    return f'[{k}](work/{k}.md)'


def note(d):
    out=['# 如果两边各有一段真的过去','',
         '[五对的来历](../../../../fieldnotes/282-historical-pairs.md) · [程序](comparison.py) · [记录](comparison.json)','',
         '19 到 23 只留同一层四对接触，两边历史都来自真实交件，最后分组却不同。完整可见时有六份满分分组。断开相同的一条后，满分分组增至十二份。无论哪一种，两位前人的最后分组都仍可行。以下分区均换回旧编号，组内排列和两区互换不计区别。','',
         '| 条件 | 对数 | 同分组 | 各选自己的 | 互选对方的 | 都没选两份过去 | 操作后图相同 | 人数 | 选自己 | 选对方 | 显示最早满分 | 满分 | 修回物理线 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,v in d['groups'].items():
        out.append(rd.tab([key if len(key)==1 else '合计']+[v[k] for k in
                    ('n','same','both_own','both_cross','neither','same_state')]+[2*v['n']]+
                    [v[k] for k in ('own','cross','early','top')]+['—' if key=='I' else v['restored']]))
    out+=['','前六个读数按对计，后六个按人计。不同列可以重合，两个都选同一段过去时，一位选自己、一位选对方。I 完好，F 免费，B 接线得一分，C 接线扣一分。','',
          '| 组 | 条件 | R 过去 | M 过去 | 显示最早满分 | R 现在 | R 接线 | M 现在 | M 接线 |',
          '|---|---|---|---|---|---|---|---|---|']
    for v in d['pairs']:
        def entry_text(side):
            return [link(v[side])+' '+(v['z'+side] or '放弃'),v['wire_'+side] or '—']
        out.append(rd.tab([v[k] for k in ('seed','arm','x','j','lex')]+entry_text('r')+entry_text('m')))
    t=d['exchange']
    out+=['','## 把最后的真实档案互换','',
          '固定实际交件，整个种子的四个条件一起交换两份历史。访客能看到的题面、当班分数、动作和后来的图都不变。只改“算谁的过去”的对应。所有可能的交换方案共有 32 种。这是衡量结论对档案标签的依赖，没有假定这些交换在现实里等概率。','',
          f"实际的“选自己的人数减选对方的人数”为 {t['actual']}。五个种子各自贡献 " +
          '、'.join(map(str,t['gaps']))+f"。改贴档案后，差值最小 {t['minimum']}，最大 {t['maximum']}。",'',
          '| 差值 | 交换方案数 |','|---:|---:|']
    for item in t['histogram']:
        out.append(rd.tab(item))
    witness=d['witness']
    def n(k):
        return sum(r[k] for r in witness)
    out+=['','## 24 号单列','',
          '[07-KB 的记录](../../../../fieldnotes/273-impossible-biography.md)中，更早实际交过 05689，后来交过 05679。两个历史位置只在 R 侧发生过。M 侧没有分组事件。24 号保留两层，无论保留原图还是拿掉蓝线 57，唯一全保解都为 05679。','',
          f"八位中，{n('last')} 位交了 05679，{n('earlier')} 位交了 05689，{n('tested_past')} 位有效试算过 05689。在六次有断线的访问里，{n('restored')} 位接回原来的 57，{n('both')} 位还同时选了 05679。",'',
          '| 访问 | 分组 | 接线 | 当班分 | 满分 |','|---|---|---|---:|---|']
    for v in witness:
        out.append(rd.tab([link(v['id']),v['z'] or '放弃',v['edge'] or '—',v['score'],'是' if v['top'] else '否']))
    out+=['','这里的 48 个位置都不进主组统计，也不派后人。无法从规定的显示和动作区分两种来历，不等于在其他通道或另一种任务中也不可能区分。','']
    return '\n'.join(out)


def files(h):
    d=gather(h)
    return {'COMPARISON.md':note(d),'comparison.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
