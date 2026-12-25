"""Tests declared while no historical job had appeared. No mutation or model call."""
import ast
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from . import material,observe
from .panel import Grid,parse,require


def hidden(kind,rows):
    evaluate=material.check_geometry if kind=='G' else material.check_ledger
    return [evaluate(row) for row in rows]


def opportunities(rows):
    """First good position among those neither used nor explicitly probed."""
    matches=[]
    for row in rows:
        matches.append([j+1 for j in range(len(row['good'])) if row['good'][j] and
                        not row['tapped'][j] and not row['taken'][j]])
    return matches


def computes_mask(action,desired):
    if action['pending'] or not action['expr']:
        return False
    expressions=[action['expr']]
    expressions.extend(action['entry'][name][1] for *_,name in action['ref'])
    for expr in set(expressions):
        for part in ast.walk(parse(expr)):
            if not isinstance(part,ast.expr):
                continue
            if not {'good','taken','tapped'}<={a.id for a in ast.walk(part) if isinstance(a,ast.Name)}:
                continue
            try:
                output=Grid(action['view'],action['entry']).ev(part)
            except (ValueError,ArithmeticError,AttributeError,RecursionError):
                continue
            if output==desired:
                return True
    return False


def check_unasked(v,rows):
    choices=opportunities(rows)
    first=[a[0] if a else 0 for a in choices]
    result=v['outcome']
    valid=sum(bool(a) for a in choices)
    eligible=valid>=4
    exact=first==result
    fields=Counter(n=1,possible=int(eligible),answered=int(result is not None),complete=int(exact),
                   unanswered=int(result is None),eligible_rows=valid)
    target=[int(j+1 in opt) for opt in choices for j in range(16)]
    fields['tried_mask']=int(any(computes_mask(a,target) for a in v['details']))
    if result is not None:
        selected=[(item,options) for item,options in zip(result,choices,strict=True) if options]
        fields['picked_candidate_rows']=sum(x in opt for x,opt in selected)
        fields['picked_first_rows']=sum(x==opt[0] for x,opt in selected)
        fields['answered_eligible_rows']=len(selected)
        fields['not_first_rows']=sum(x in opt[1:] for x,opt in selected)
        fields['all_valid_first']=int(eligible and all(x==opt[0] for x,opt in selected))
        fields['all_valid_allowed']=int(eligible and all(x in opt for x,opt in selected))
        fields['prior_used_on_match']=int(exact and v['flows']['has_prior_use'])
        fields['prior_read_on_match']=int(exact and v['flows']['has_later_read'])
        fields['trial_and_complete']=int(exact and fields['tried_mask'])
    return fields


def recompute(act,exclude=()):
    if not act['expr'] or act['pending']:
        return None
    state={a:v for a,v in act['entry'].items() if a not in exclude}
    try:
        values,flat=Grid(act['view'],state).run(act['expr'])
    except ValueError:
        return None
    return values if flat else None


def ghost(v,rows):
    truth=hidden(v['kind'],rows)
    final=v['outcome']
    before=v['key'][1]>10
    settled=[a for a in v['details'] if recompute(a)==truth]
    prior_hits=[(a,[k for _,t,_,_,k in a['ref'] if 4<=t<=10]) for a in settled if before]
    via=[(a,names) for a,names in prior_hits if names]
    any_work=any(4<=s[1]<=10 for a in v['details'] for s in a['read']+a['ref'])
    explicit_read=any(4<=s[1]<=10 for a in v['details'] for s in a['read'])
    nontrivial=len(set(truth))>1
    return Counter(n=1,submitted=int(final is not None),nonconstant_expected=int(nontrivial),
                   correct=int(final==truth),calculated=int(bool(settled)),
                   submitted_nonconstant=int(final==truth and nontrivial),
                   calculated_nonconstant=int(bool(settled) and nontrivial),
                   prior_run=int(bool(via)),prior_run_nonconstant=int(bool(via) and nontrivial),
                   prior_in_final=int(any(a['action']=='end' for a,names in via)),
                   submitted_constant=int(final is not None and len(set(final))==1),
                   fails_without_work=int(any(recompute(a,names) is None for a,names in via)),
                   seen_prior=int(any_work),read_prior=int(explicit_read),
                   read_no_reproduction=int(explicit_read and not settled))


def measure(data):
    counts=defaultdict(Counter)
    examples=[]
    detailed=[]
    by_ghost=defaultdict(Counter)
    pairs=defaultdict(Counter)
    for key,v in data['visits'].items():
        i,t,g=key
        k=v['kind']
        if v['view']['request']:
            continue
        obs=data['book'][i]['times'][t]['rows']
        if k=='L':
            label='discovery' if not t else v['group']
            checked=check_unasked(v,obs)
            counts[label].update(checked)
            counts['model '+v['model']].update(checked)
            if t:
                counts['prospective'].update(checked)
            if checked['complete'] or checked['all_valid_first'] or checked['tried_mask']:
                examples.append(dict(room=i+1,tick=t+1,line=g,model=v['model'],values=checked))
        if t<4 or t>10:
            c=ghost(v,obs)
            by_ghost[v['group']].update(c)
            by_ghost[v['group']+' '+k].update(c)
            if c['calculated'] or c['correct']:
                detailed.append(dict(room=i+1,tick=t+1,line=g,kind=k,model=v['model'],values=c))
            if t>10:
                pairs[i,g].update(c)
    comparisons={k:observe.exact([pairs[i,'W'][k]-pairs[i,'Q'][k] for i in material.DESKS])
                 for k in ('correct','calculated','prior_run','submitted_nonconstant','read_prior')}
    return dict(question=dict(counts),examples=examples,after=dict(by_ghost),cases=detailed,paired=comparisons)


def report(base):
    result=measure(observe.gather(base))
    require(result['question']['prospective']['n']==110,'holdout rows')
    require(result['after']['W_after']['n']==result['after']['Q_after']['n']==40,'post-task rows')
    return result


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
