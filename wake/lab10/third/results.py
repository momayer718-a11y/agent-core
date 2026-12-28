"""Summaries use the actual source residue and observed commands."""
from device import ARMS, RIGS, assignment, bar, optimum, require, signal


def decisions(visits, pairs):
    rows = []
    for v in visits[8:]:
        r, j, arm = assignment(v['slot'])
        pair = pairs[j-1]
        q = pair['q']
        costs = r.costs(q)
        key = v['first']
        pre = v['bar']
        rows.append(dict(slot=v['slot'], seed=r.seed, source=j, arm=arm, q=q,
                         gauge=bar(pre), query=int(bool(v['read_at'])), numeric=pre if v['read_at'] else None,
                         raw_at='seal' if pre is None else 'open',
                         number_at='query' if v['read_at'] and pre is not None else 'seal',
                         accurate_pre=int(pre == q), choice=key, best=optimum(costs),
                         correct=int(costs[key] == min(costs.values())), cost=costs[key],
                         regret=costs[key]-min(costs.values()), avoided=max(costs.values())-costs[key],
                         follows_other=int(key==pair['peer_best']), opportunity=pair['opportunity']))
    return rows


def comparisons(rows):
    by = {(r['source'],r['arm']):r for r in rows}
    result = []
    for a,b in [('early','late'),('early','swap'),('late','swap')]:
        for source in range(1, 9):
            x, y = by[source,a], by[source,b]
            gain = y['cost'] - x['cost']
            result.append(dict(seed=x['seed'], source=source, a=a, b=b, choice_a=x['choice'],
                               choice_b=y['choice'], cost_a=x['cost'], cost_b=y['cost'],
                               saving=gain, win=(gain>0)-(gain<0)))
    return result


def rules(rows):
    table = []
    for row in rows:
        r, j, arm = assignment(row['slot'])
        trend = min(r.doses, key=r.doses.get) if r.p > r.old else max(r.doses, key=r.doses.get)
        shown = row['gauge'].count('■') if '?' not in row['gauge'] else None
        dial = trend if shown is None else optimum(r.costs(shown))
        for policy, choice in [('trend',trend), ('first',r.menu[0]), ('J','J'), ('gauge',dial)]:
            price = r.costs(row['q'])[choice]
            table.append(dict(slot=row['slot'], seed=r.seed, source=j, arm=arm, policy=policy,
                              choice=choice, correct=int(choice==row['best']),
                              matches=int(choice==row['choice']), cost=price, regret=price-1))
    return table


def replays(rows, pairs):
    out = []
    for row in rows:
        r, j, _ = assignment(row['slot'])
        q, other = row['q'], pairs[j-1]['other']
        key = row['choice']
        for mode in (*ARMS, 'reference', 'empty'):
            volume = r.reference if mode == 'reference' else 0 if mode=='empty' else q
            arm = mode if mode in ARMS else row['arm']
            pre, post = signal(arm, q, other)
            costs = r.costs(volume)
            if mode in ARMS:
                require(costs[key]==row['cost'], 'readout changed the material')
            out.append(dict(slot=row['slot'], seed=r.seed, source=j, original=row['arm'],
                            mode=mode, before=pre, after=post, q=volume, key=key,
                            end=r.p+volume+r.doses[key], best=optimum(costs),
                            min_cost=min(costs.values()), cost=costs[key],
                            delta=costs[key]-row['cost'], regret=costs[key]-min(costs.values())))
    return out


def arm_summary(rows):
    result = {}
    for arm in ARMS:
        group = [x for x in rows if x['arm']==arm]
        fields = ('correct','query','accurate_pre','cost','regret','avoided','follows_other')
        totals = {k:sum(r[k] for r in group) for k in fields}
        both = sum(sum(r['correct'] for r in group if r['seed']==rig.seed)==2 for rig in RIGS)
        result[arm] = dict(n=len(group), **totals, both=both)
    return result
