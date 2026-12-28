"""Post hoc diagnostics. A lost pair is a lost opportunity, not a negative outcome."""
from collections import Counter,defaultdict
from . import flag,geometry,criteria,environments as e


def contrast(rows,observations,exclude):
    cells=defaultdict(dict)
    for r in rows:
        if r['name'] in exclude:
            continue
        key=(r['seed'],r['model'],r['arm'] in 'AC')
        side='explained' if r['arm'] in 'AB' else 'hidden'
        e.check(side not in cells[key],'duplicate side')
        cells[key][side]=r
    summary=Counter()
    by=defaultdict(Counter)
    for (i,m,same_name),pair in cells.items():
        if len(pair)!=2:
            continue
        for counter in [summary,by[i]]:
            counter['pairs']+=1
            for a,r in pair.items():
                counter[a+'_role']+=observations[r['name']]['role']
                counter[a+'_flag']+=int(tuple(r['answer'].get('value',[]))==flag.column(i))
    return dict(summary=summary,kept_seeds=len(by),complete_seeds=sum(c['pairs']==8 for c in by.values()),
                semantic=criteria.sign([q['explained_role']-q['hidden_role'] for _,q in sorted(by.items())]),
                printed=criteria.sign([q['hidden_flag']-q['explained_flag'] for _,q in sorted(by.items())]))


def report(rows,problems):
    rows=[r for r in rows if not r['phase']]
    scores={r['name']:geometry.outcome(r) for r in rows}
    all_issues=set(problems)&scores.keys()
    retried={k for k in all_issues if problems[k].get('retried')}
    rejected={k for k,s in scores.items() if s.get('has_reject')}
    retry_blocks={scores[x]['seed'] for x in retried}
    groups=dict(full=set(),no_followup=retried,no_app_exception=all_issues,no_rejection=all_issues|rejected,
                no_followup_seed={k for k,v in scores.items() if v['seed'] in retry_blocks})
    for m in e.MODELS:
        groups['drop '+m]={k for k,v in scores.items() if v['model']==m}
    summary={k:dict(skip=len(ex),**contrast(rows,scores,ex)) for k,ex in groups.items()}
    per_model=Counter(scores[k]['model'] for k in all_issues)
    return dict(groups=summary,issues=per_model)
