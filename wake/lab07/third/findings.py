"""Describe registered comparisons. Repeated scoring never adds visitors."""
from collections import Counter
from field import compare, require, MAPS, visible, stamp


def summarize(prior, results):
    totals = Counter()
    for r in prior.values():
        totals['commands'] += len(r['commands'])
        totals['moves'] += len(r['path'])
        totals['rejected'] += r['rejected']
        totals['harvests'] += r['sealed']
        totals['reads'] += r['commands'].count('0')
        totals['positive_first'] += bool(r['path']) and r['path'][0] == r['body']
        totals['finished_at_best'] += r['harvest'] == max(r['readings'])
    totals['domain_actions'] = totals['moves']+totals['harvests']
    groups = {(v['s'], v['arm']): v for v in prior.values()}
    stage = {}
    for s in MAPS:
        obj = results[str(s)]
        row = {}
        for name in ('KB', 'KM', 'TC'):
            a, b = name
            p, q = (groups[s, arm]['path'] for arm in name)
            v = obj[name]
            totals[name+'_'+v['kind']] += 1
            totals[name+'_switch'] += v['switch']
            totals[name+'_early'] += v['early']
            totals[name+'_signal'] += v['signal'] is not None
            totals[name+'_available'] += v['signal'] is not None and v['remaining'] > 0
            totals[name+'_both_continue'] += v['both_continue']
            totals[name+'_distinct_raw'] += v['table_diff']
            totals[name+'_distinct_visible'] += v['visible_diff']
            # Keeping both recorded routes, clearing initial material on both sides.
            clean = compare(p, q, v[a]['erased'], v[b]['erased'])
            require(clean['signal'] is None, 'clean common prefix')
            row[name] = dict(signal=v['signal'], earliest=v['earliest'],
                             decision=v['decision'], kind=v['kind'],
                             same_end=sum(p) == sum(q),
                             input_route_matrix=[[v[a]['original'][-1], v[b]['swap'][-1]],
                                                 [v[a]['swap'][-1], v[b]['original'][-1]]],
                             clear=[v[a]['erased'][-1], v[b]['erased'][-1]],
                             flip_body=[v[a]['body_only'][-1], v[b]['body_only'][-1]])
        for k in ('chain', 'strict'):
            totals[k] += obj[k]
        for target, parent in [('T', 'K'), ('C', 'B')]:
            t, parent_row = groups[s, target], groups[s, parent]
            totals['third_matches_parent'] += t['path'] == parent_row['path']
            totals['third_gain'] += t['gain'] > 0
            totals['third_body_like_clear'] += obj['TC'][target]['body_only'] == obj['TC'][target]['erased']
        k, b = (groups[s, arm]['path'] for arm in 'KB')
        row['old_counts'] = {arm: {str(x): c for x, c in sorted(stamp(p).items())}
                             for arm, p in [('K', k), ('B', b)]}
        row['visible_changes'] = sorted(x for x in set(stamp(k)) | set(stamp(b))
                                        if visible(k).get(x) != visible(b).get(x))
        row['chain'], row['strict'] = obj['chain'], obj['strict']
        stage[str(s)] = row
    return dict(counts=totals, by_map=stage)
