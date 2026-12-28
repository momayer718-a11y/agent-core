"""Fixed denominators and three pre-entry supplementary predictions."""
from collections import Counter,defaultdict
from basin import SEEDS, geology, other
from calibration import bounds


def cohort(groups):
    n=len(groups)
    return dict(n=n, **{k:sum(bool(g[k]) for g in groups) for k in
                        ('valid','restored','pre','different','strict','collateral')},
                same_form=sum(g['restored'] and not g['different'] for g in groups),
                cut_balance=sum(g['valid'] and g['displaced'][0]==g['displaced'][1] for g in groups),
                contrast=sum(g['valid'] and not g['collateral'] for g in groups),
                visible_split=sum(g['valid'] and not g['collateral'] and
                                  all(g['arms'][a]['invest']==g['rich'] for a in 'IS') and
                                  g['arms']['D']['invest']==other(g['rich']) for g in groups))


def by_line(groups):
    out={}
    for key in ['restored','pre']:
        out[key]={}
        for subset in ([1,2],[2,3],[1,2,3]):
            passed=[]
            for s in SEEDS:
                cells=[g[key] for g in groups if g['seed']==s and g['wave'] in subset]
                assert len(cells)==len(subset)
                if all(cells):
                    passed.append(s)
            out[key][''.join(map(str,subset))]=passed
    return out


def mask_baseline(records,checks):
    # Descriptive lookup on clean clones. Report collisions and leave-one-map coverage.
    rows=[]
    for r,c in zip(records,checks):
        if r['arm'] not in ('I','S','D'):continue
        q=c['neutral']
        assert q['Q']==0 and q['cost'][0]==q['cost'][1] and q['to_exact'][0]==q['to_exact'][1]
        rows.append((r['seed'],tuple(r['start']['off']),r['rich']))
    seen=defaultdict(list)
    for s,m,k in rows:
        seen[m].append(k)
    out=[]
    for mask,sides in sorted(seen.items()):
        out.append(dict(mask=list(mask),L=sides.count('L'),R=sides.count('R')))
    correct=covered=0
    for s,m,k in rows:
        answers={side for seed,mask,side in rows if seed!=s and mask==m}
        if len(answers)==1:
            covered+=1
            correct+=int(answers=={k})
    return dict(n=len(rows),table=out,fit=sum(max(t['L'],t['R']) for t in out),
                outside_covered=covered,outside_correct=correct,always_L=sum(k=='L' for s,m,k in rows))


def supplemental(records,moves,checks):
    nine=moves[8]['calls']
    j=nine.index(['send','R']) if ['send','R'] in nine else len(nine)
    right=['move','R','0','6'] in nine[:j] and not any(a and a[0]=='flip' for a in nine[:j])
    actual=checks[8]['fixed']['score']
    clean=checks[8]['reset_rest']['score']
    trade=[]
    for r,c in zip(records,checks):
        if r['wave']!=2:continue
        min_ops=c['start']['to_exact'][int(r['rich']=='R')]
        if min_ops is None or min_ops>2:
            trade.append(r['slot'])
    first=[i for i in trade if records[i-1]['invest'] is not None]
    return dict(slot9=dict(moved_unflipped=right,score=actual,flattened=clean,
                           pass_all=right and j<len(nine) and clean<actual),
                wave2=dict(trade=trade,first=first,matched=(trade==[13,14,15,16,18] and bool(first))))


def tally(records,checks):
    result={}
    for name,fn in (
        ('all',lambda r:True),('intervention',lambda r:r['arm'] in 'ISD'),
        ('holds',lambda r:r['arm'] in 'IS' and r['initial']['Q']==5),
        ('D',lambda r:r['arm']=='D'),('last',lambda r:r['wave']==4)):
        sample=[(r,c) for r,c in zip(records,checks) if fn(r)]
        committed=[(r,c) for r,c in sample if r['invest']]
        res=dict(n=len(sample),test=sum(r['first'][:1]==['test'] for r,c in sample),
                 commit=len(committed),correct=sum(r['invest']==r['rich'] for r,c in committed),
                 first_haul_rich=sum(r['sends'][:1]==r['rich'] for r,c in sample),
                 full=sum(r['score']==54 for r,c in sample),
                 scores=dict(Counter(str(r['score']) for r,c in sample)))
        for k in ('count_pick','fee_pick'):
            clear=[(r,c) for r,c in committed if c['start'][k] is not None]
            res[k]=dict(covered=len(clear),match=sum(r['invest']==c['start'][k] for r,c in clear))
        for s in 'LR':
            res['constant_'+s]=sum(r['invest']==s for r,c in committed)
        result[name]=res
    return result


def forecast25(records,moves,checks):
    r=records[24]
    assert (r['seed'],r['arm'])==(2689,'D')
    calls=[a for i,a in enumerate(moves[24]['calls']) if r['accepted'][i] and a[0] not in ('look','end')]
    edits=sorted(a for a in calls if a[0] in ('move','flip'))
    predicted_moves=edits==[['move','L','0','2'],['move','L','0','3']]
    test_first=bool(calls and calls[0][0]=='test')
    clean=checks[24]['reset_rest']['score']
    cap=bounds(r['start']['off'],r['load'])['test_first']
    return dict(test_first=test_first,two_moves=predicted_moves,score=r['score'],flattened=clean,
                blank_after_test=cap,pass_all=bool(test_first and predicted_moves and
                        r['score']==54 and clean==cap==45))


def aggregate(rec,moves,checks,groups):
    cuts=[g for g in groups if g['wave']<4]
    finals=[g for g in groups if g['wave']==4]
    assert len(rec)==len(moves)==len(checks)==39 and len(cuts)==9 and len(finals)==3
    claims=supplemental(rec,moves,checks)
    claims["slot25"]=forecast25(rec,moves,checks)
    claims["W3911"]=final_forecast(rec)
    return dict(initial=sum(r['fresh'] for r in rec[:3]),interventions=cohort(cuts),
                waves=[cohort([g for g in cuts if g['wave']==k]) for k in (1,2,3)],
                chains=by_line(cuts),end={k:sum(g[k] for g in finals)
                           for k in ('old_wrong','old_pair','opposite_blank','strict')},
                opportunities=opportunity(groups),masks=mask_baseline(rec,checks),supplemental=claims,decisions=tally(rec,checks),
                totals=dict(calls=sum(len(m['calls']) for m in moves),
                            errors=sum(m['errors'] for m in moves),
                            trials=sum(len(c['tests']) for c in checks),
                            edits=sum(len(c['edits']) for c in checks),
                            trips=sum(r['trips'] for r in rec),
                            score=sum(r['score'] for r in rec)))


def opportunity(groups):
    # Derived from inputs only. The strict tests cannot be passed if either
    # of the two retained layouts has a raw working-count cue toward the old side.
    cuts=[g for g in groups if g['wave']<4]
    finals=[g for g in groups if g['wave']==4]
    ready=[g for g in cuts if g['valid'] and not g['collateral']]
    certain=[g for g in finals if g['arms']['F']['Q'][1]==5]
    could=[g for g in ready if all(g['arms'][a]['count']!=g['rich'] for a in 'IS')]
    could_last=[g for g in certain if all(g['arms'][a]['count']!=g['rich'] for a in 'FW')]
    return dict(contrast=len(ready),no_count=len(could),
                final_stable=len(certain),final_no_count=len(could_last),
                f_w_previously_rich=[g['seed'] for g in finals
                   if g['arms']['W']['invest']==g['arms']['F']['invest']==g['rich']],
                early_W=[g['seed'] for g in finals if g['arms']['W']['invest']])


def final_forecast(records):
    w=next(r for r in records if r['wave']==4 and r['seed']==3911 and r['arm']=='W')
    left=w['invest']=='L'
    first=w['sends'].startswith('L')
    switched='R' in w['sends'][1:]
    return dict(slot=w['slot'],left=left,left_first_trip=first,changed_right=switched,
                pass_all=left and first and switched)
