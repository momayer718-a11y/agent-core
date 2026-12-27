"""Leave observed decisions intact. Compare assignments to marginal rules and loss thresholds."""
import sys
from . import draw, results, pages, optimum as opt, slack
from .surface import dump, require


def classify(v,info):
    mode,arm=v['m'],v['a']
    a=arm if arm!='Y' else 'X'
    ref=info['totals'][mode]
    keys=ref['assignments']
    matching=v['assignment'] is not None and tuple(v['assignment']) in keys
    minimum=min(ref['regret'][a])
    real=arm in 'AB'
    gap=info['loss'][arm]['loss'] if mode=='F' and real else None
    loss=v['top']-v['score'] if v['assignment'] else None
    forced=gap is not None and loss is not None and loss<gap
    if forced:
        require(v['match']=='+','claimed score guarantee broke')
    if matching:
        require(loss in ref['regret'][a],'shortcut mismatch')
    return dict(id=v['id'],b=v['b'],m=mode,arm=arm,real=real,matches=matching,can_win=minimum==0,
                beats=loss is not None and loss<minimum,loss=loss,baseline=minimum,guarantee=gap,
                forced=forced,positive=v['match']=='+',ways=len(keys),took=v['assignment'] is not None)


def describe(rows):
    tags=('matches','can_win','beats','forced','positive','took')
    return {'n':len(rows)} | {k:sum(v[k] for v in rows) for k in tags}


def analyze(history):
    data=results.analyze(history)
    task=slack.analysis()
    rows=[classify(v,task[str(v['b'])]) for v in data['rows']]
    summary={}
    for key,blocks in [('seen',range(1,6)),('held',range(6,11)),('all',draw.GROUPS)]:
        for mode in 'FC':
            for group in ('AB','XY'):
                subset=[q for q in rows if q['b'] in blocks and q['m']==mode and q['arm'] in group]
                summary[key+'-'+mode+'-'+group]=describe(subset)
    return dict(rows=rows,summary=summary)


def note(z):
    out=['# 哪些实际交件可以仅凭总量做出来','',
         '[先问的问题](../../../fieldnotes/184-one-move.md) · [所有上限与门槛](SLACK.md) · [真实选择](RESULTS.md) · [数值](choices.json)','',
         '这里比较一种具体办法。F 不限容量时，每行都选列合计最大的口。C 有容量限制时，按行合计和列合计相同一一分配。遇到并列，允许所有满足条件的指派。这个办法只使用保留和重排时刻意保持相同的量。不代表所有可想象的简单算法。','',
         '| 范围 | 模式 | 表 | 交件 / 人数 | 实交与合计法相同 | 合计法有满分解 | 实交严格胜过合计法 | 实交可凭回报保证方向 / 实际方向为正 |',
         '|---|---|---|---:|---:|---:|---:|---:|']
    for key,title in [('seen','发现例'),('held','追加'),('all','合计')]:
        for m in 'FC':
            for ab in ('AB','XY'):
                s=z['summary'][key+'-'+m+'-'+ab]
                forced=f"{s['forced']} / {s['positive']}" if m=='F' and ab=='AB' else '—'
                out.append(f"| {title} | {m} | {ab} | {s['took']} / {s['n']} | {s['matches']} | {s['can_win']} | {s['beats']} | {forced} |")
    out+=['','只在 F 的真实对应上看严格偏向原侧。若这个人少收的件数小于失去方向所需的最小损失，只凭这个分数就已经能推知该方向。不能把这部分成功另算成主动寻找来源。','',
          '## 逐个复查','',
          '合计法少收取所有并列指派中的最小差距。末列只在方向可判时使用。实收少于最高的差值和合计法相比严格更小才计胜过。','',
          '| 访问 | 实交少收 | 合计法少收 | 逐项相同 | 失去方向至少少收 | 实交分数保证方向 |',
          '|---|---:|---:|---|---:|---|']
    for r in sorted(z['rows'],key=lambda x:x['id']):
        loss=r['loss'] if r['took'] else '未交'
        same='是' if r['matches'] else '否'
        g=r['guarantee']
        force=('是' if r['forced'] else '否') if g is not None else '—'
        out.append(f"| [{r['id']}](live/{r['id']}.md) | {loss} | {r['baseline']} | {same} | {g if g is not None else '—'} | {force} |")
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    history=pages.replay(strict='--partial' not in sys.argv)
    data=analyze(history)
    print(dump({k:q for k,q in data['summary'].items() if k.startswith('all')}))
    if '--partial' not in sys.argv:
        opt.write_files({'choices.json':dump(data)+'\n','CHOICES.md':note(data)},'--write' in sys.argv)
