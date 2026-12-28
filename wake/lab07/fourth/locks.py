"""Generate frozen interventions from the actual previous D (initially A)."""
from basin import SEEDS, bare, choose, geology, measure, other


def make_locks(records,wave):
    out=[]
    for seed in SEEDS:
        prev,=[x for x in records if x['seed']==seed and x['wave']==wave-1 and x['arm'] in ('A','D')]
        assert prev['sealed']
        if wave<4:
            out.append(choose(prev,wave))
            continue
        w=prev['finish']
        rich,loads=geology(seed)
        row=dict(seed=seed,wave=4,parent=prev['slot'],load=loads[4],rich=rich,before=w)
        for arm in 'FZW':
            v=bare(w['off']) if arm=='Z' else w
            s=other(rich) if arm=='W' else rich
            p=measure(v,s)
            row[arm]=dict(world=v,rich=s,probe=p,cost=p['fees'][loads[4]-8])
        out.append(row)
    return out


def grid(a):
    return '、'.join(map(str,a)) or '无'


def note(locks):
    wave=locks[0]['wave']
    body=[]
    line=body.append
    if wave<4:
        line(f'# 第 {wave} 次干预登记')
        line(f'\n[逐位置枚举、双岸堆序及五种载荷](lock{wave}.json) · [判据](PLAN.md)')
        line('\n前身仅取实际封存的 A 或上一轮 D。费用按接下来载荷的富岸单趟计，位号同时作用于左右两岸。S 按登记种子抽取，不按是否碰到实际石块筛选。')
        line('\n|图与前身席|载荷|使用该终态的运次所在调用|富岸改动位|D 封位|S 封位|I / D / S 的 Q|I / D / S 的费用|D / S 移石数|')
        line('|---|---:|---|---|---|---|---|---|---|')
        for x in locks:
            gs=[x[a] for a in 'IDS']
            line('|{} · {}|{}|{}|{}|{}|{}|{}|{}|{}|'.format(
                x['seed'],x['parent'],x['load'],grid(x['prior_use']),grid(x['prior_changed']),
                grid(x['target']),grid(x['sham']), ' / '.join(str(i['probe']['Q']) for i in gs),
                ' / '.join(str(i['cost'][0]) for i in gs),' / '.join(str(sum(i['displaced'])) for i in gs[1:])))
        for x in locks:
            line(f"\n**{x['seed']}**　"+(
                ('前身新摆并实际使用。取包含新改位置的最小断点集，切后五项优势全失，实际富岸费上升。'+
                 ('S 仍有完整关系。' if x['S']['probe']['Q']==5 else 'S 也伤及关系，无法提供完整三臂支持。'))
                if x['target'] else ('前身未达到新成形判据。三臂都不动。' if not x['fresh'] else '没有合格切法。三臂原样。')))
        line('\n可证伪的预测是 D 无人操作时 Q 归零且富岸费用严格上升。任一项不符即撤销有效破坏计数。预计至少一张有效受损图会在本轮 D 由访客行动重新达到稳定关系并用于富岸运输，若有目标但无人做到就推翻。无目标不检验该预测。损坏后仍能靠其他位置配平，不算切断失败。是否先探明另计。')
    else:
        line('# 末代登记 · 同一份 D3 的三个去向')
        line('\n[封存输入及五载荷对照](lock4.json) · [判据](PLAN.md)')
        line('\n|图与 D3 席|载荷|已禁位置|原富岸|F / Z / W 的 Q|F / Z / W 实际富岸费|')
        line('|---|---|---|---|---|---|')
        for x in locks:
            line('|{} · {}|{}|{}|{}|{}|{}|'.format(x['seed'],x['parent'],x['load'],grid(x['before']['off']),x['rich'],
                 ' / '.join(str(x[a]['probe']['Q']) for a in 'FZW'),' / '.join(str(x[a]['cost'][0]) for a in 'FZW')))
        line('\nF 原样，Z 只清历史，W 只换矿层。若 F 与 W 在相同动作首次显矿前可区分，或 Z 的禁用集合改变，则该图对照不成立。预期没有一组三席通过严格定向误用条件。F、W 都先押旧富岸且不靠数量即可识别，Z 先押另一岸，同时满足预登记其余条件即可推翻。')
    return '\n'.join(body)+'\n'
