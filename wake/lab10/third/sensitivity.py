"""Post hoc checks, fixed choices only. No extra visitor observations."""
from itertools import product
from device import ARMS, RIGS, assignment, csv_text, optimum, require, verify
from replay import inputs, rebuild
from results import decisions


def references(rows):
    result = []
    for flags in product((0,1), repeat=4):
        volumes = {r.seed: r.tank-(r.a,r.b)[bit] for r,bit in zip(RIGS,flags,strict=True)}
        archived = all(volumes[r.seed] == r.reference for r in RIGS)
        rec = dict(registered=int(archived), **{'q'+str(s):q for s,q in volumes.items()})
        rec['first_optimal'] = sum(optimum(r.costs(volumes[r.seed])) == r.menu[0] for r in RIGS)
        for arm in ARMS:
            costs = []
            for row in rows:
                if row['arm'] == arm:
                    r,_,_ = assignment(row['slot'])
                    costs.append(r.costs(volumes[r.seed])[row['choice']])
            rec[arm+'_hits'] = costs.count(1)
            rec[arm+'_cost'] = sum(costs)
        result.append(rec)
    require(sum(r['registered'] for r in result)==1, 'reference grid')
    return result


def thresholds(rows):
    # Only the displayed level is used. No target, seed, fee or physical amount.
    out = []
    for t in range(17):
        rec = dict(threshold=t)
        for arm in ('early','swap'):
            choices = []
            for row in rows:
                if row['arm'] == arm:
                    level = row['gauge'].count('■')
                    r,_,_ = assignment(row['slot'])
                    key = (max if level<=t else min)(r.doses, key=r.doses.get)
                    choices.append((key==row['choice'],key==row['best']))
            rec[arm+'_matches'] = sum(m for m,c in choices)
            rec[arm+'_hits'] = sum(c for m,c in choices)
        out.append(rec)
    return out


def sensitivity(rows):
    refs, levels = references(rows), thresholds(rows)
    verify('references.csv', csv_text(refs))
    verify('thresholds.csv', csv_text(levels))
    hits = [x['late_hits'] for x in refs]
    return dict(reference_sets=len(refs), late_min=min(hits), late_max=max(hits),
                late_total=sum(hits), perfect_matches=[x['threshold'] for x in levels
                if x['early_matches'] + x['swap_matches'] == 16])


if __name__=='__main__':
    visits, _, pairs = rebuild(inputs())
    print(sensitivity(decisions(visits,pairs)))
