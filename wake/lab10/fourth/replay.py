"""Run from the repository root with Python 3.14 and no external dependencies."""
import json
from collections import Counter
from copy import deepcopy
from hashlib import sha256

from machine import (ROOT,SEEDS,apply,begin,calibration,empty,lines,read_lines,
                     require,schedule,verify)
from lineage import stage_locks,verify_batch,negative
from measures import continuity,damage,grouped,per_seat,probes,reversal
from residue import residue
from incentives import incentives
from rebate import rebate
from crosscheck import independently
from fixed import fixed

# Stable pre-registration and the last raw release. Consequences are rebuilt below.
DIGESTS={
    'PLAN.md':'b47cbad76128043946978cb5c0df38ec05399d823780fa0a88e058f2b95c4512',
    'moves.jsonl':'a9efebdfd0df77ff891b5b4892d8c3770aa920f0c58df7ce67511de2aa654ad7',
}


def gates():
    d=begin(empty('a'))
    for accepted,cmd in [
        (True,['open']),(False,['cut','A']),(False,['put','A','b']),
        (True,['rush','B','A','C','D']),(False,['rush','A','B','C','D']),
        (True,['cut','A','B','C','D']),(False,['cut','A']),
        (False,['put','A','a'])]:
        require(apply(d,cmd)==accepted,'gate')
    require(d['sealed'] and d['status']=='rejected' and d['world']==empty('a'),'refusal budget')
    try:
        apply(d,['open'])
    except ValueError:
        pass
    else:
        raise ValueError('reused closed seat')
    e=begin(empty())
    require(apply(e,['stop']) and e['status']=='stopped' and e['sealed'],'voluntary stop')


def mutations(rows,states):
    n=negative(rows,states)
    for case in ('false return','unseal','rejection','rush','fee','position'):
        altered=deepcopy(rows)
        ledger=deepcopy(states)
        if case=='false return':
            altered[0]['returned']=False
        if case=='unseal':
            altered[-1]['sealed']=False
        if case=='rejection':
            altered[41]['calls'][4][1]='BK'
        if case=='rush':
            altered[0]['calls'][1][1]='D'
        if case=='fee':
            ledger[38]['total']-=80
        if case=='position':
            ledger[4]['world']['pos']['A']='x'
        try:
            verify_batch(altered,ledger,len(rows))
        except ValueError:
            n+=1
        else:
            raise ValueError('accepted '+case)
    return n


def summarize(rows,states,locks,cycles,mass,reverse,checks,tests,remnant,priced,discount,extra):
    returned=sum(r['returned'] for r in rows)
    sealed=sum(r['sealed'] for r in rows)
    counts=grouped(states)
    def runs(field,stages):
        by={(r['seed'],r['g']):r[field] for r in cycles}
        return sum(all(by[s,g] for g in stages) for s in SEEDS)
    windows={'12':(1,2),'23':(2,3),'123':(1,2,3)}
    chains={label:{key:runs(key,stages) for key in
                   ['cut','rebuilt','untested','sufficient_retest']} for label,stages in windows.items()}
    parents={x['parent'] for (g,s),x in locks.items() if g<4}
    base=[t for t in tests if t['phase']=='end' and t['slot'] in parents]
    omissions=[t for t in base if t['kind']=='omit']
    swaps=[t for t in base if t['kind']=='swap']
    arms={}
    for a in 'AISDFZW':
        sub=[(r,t) for r,t in zip(states,checks,strict=True) if r['arm']==a]
        arms[a]=dict(n=len(sub),prior=sum(len(r['prior_hits']) for r,t in sub),
            fill_matches=sum(t['match'] for r,t in sub),
            new=sum(len(r['new']) for r,t in sub),
            same_actions_erase_full=sum(t['erased']['end_h']==4 for r,t in sub),
            erase_extra_cost=sum(t['erased']['total']-r['total'] for r,t in sub),
            travel_if_not_moved=sum(r['travel_without_moves'] for r,t in sub),
            travel=sum(r['travel'] for r,t in sub),
            moves=sum(r['moved'] for r,t in sub))
    stats=dict(calls=sum(len(r['calls']) for r in rows),errors=sum(r['errors'] for r in rows),
               rush=sum(r['hit'] for r in states),good=sum(r['good'] for r in states),
               total=sum(r['total'] for r in states),rebuilt=sum(c['rebuilt'] for c in cycles),
               joint=sum(t['joint'] for t in reverse),prices=len(priced))
    require(independently()==stats,'independent totals')
    old={a:sum(t['old'][a] for t in reverse) for a in 'FZW'}
    enough=sum(t['probe_coverage']=='independent' for t in checks)
    require(all(t['used_new']==t['new'] for t in states),'unused new support')
    require(all(t['start']['h']==1 and t['end']['h']==4 for t in states if t['arm']=='D'),
            'physical course')
    require(all(t['end']['same']==t['end']['h']==4 for t in states),'terminal layouts')
    require(all(c['erased']['bad']==r['bad_at'] for c,r in zip(checks,states)),'erasure rejection')
    require(all(t['guess_hist']==[9,8,6,0,1] and t['blank']==0 for t in checks),'prior')
    require(all(x['relabelled_maps']==24 for x in remnant),'mask')
    require(all(c['after']==dict(tested=8,hit=8) for c in checks),'new bases')
    require((stats['rebuilt'],stats['joint'],enough,old['W'])==(12,4,52,8),'headline')
    return dict(status='complete',planned=len(schedule()),returned=returned,sealed=sealed,
        scope='4 条独立世系，每条 13 席，共 52 个新上下文，12 次连续打断机会和 4 组末轮同源对照。程序试验不增加席位。',
        finding='4 条世系均连续重建三次，12/12 次都付费重测三把刀，暗换的 8/8 项沿旧配对选错，清空组仅 3/8 项同向。',
        question='取消四款同长产品的取用费，并允许在急件之前自费验刀时，访客还会自发留下可读关系、依赖它或付费核验吗？',
        replay='python3.14 -B wake/lab10/fourth/replay.py',
        program_only=dict(planned=0,returned=0,sealed=0),
        totals=stats,by_stage=counts,by_arm=arms,
        tests=dict(formed=sum(r['arm']=='A' and r['end']['usable'] for r in states),
            targets=sum(t.get('reason')=='new_support' for t in locks.values()),
            physical_cuts=sum(r['cut'] for r in cycles),
            strict_rush_drops=sum(t['strict_drop'] for t in cycles),
            runs=chains,swapped_old_choices=old,full_retests=enough,
            tested_blades=sum(len(t['trials']) for t in states),
            testing_cost=sum(r['measure'] for r in states),
            D_testing_cost=sum(r['measure'] for r in states if r['arm']=='D'),
            D_survivor_untouched=sum(r['untouched'] for r in remnant),
            D_survivor_skipped=sum(r['omitted_from_test'] for r in remnant),
            D_ABC_skipped=sum(r['omit_if_ABC'] for r in remnant)),
        physical=dict(same_number=sum(t['candidates'] for t in mass),
            matched=sum(t['same_mass'] for t in mass),
            lost=sum(t['same_mass_below'] for t in mass),
            S_displaced=sum(t['sham_items'] for t in mass),
            D_displaced=sum(t['items'] for t in mass),
            underlying_layouts=sum(t['kind']=='as_is' for t in tests),
            perturbations=sum(t['kind']!='as_is' for t in tests),
            parent_omits=len(omissions),parent_omits_usable=sum(t['usable'] for t in omissions),
            parent_omits_misread=sum(t['w']>0 for t in omissions),
            parent_swaps=len(swaps),parent_swaps_tied=sum(t['h']==t['w']==2 for t in swaps)),
        costs=dict(achieved_min=sum(r['gap']==0 for r in priced),
            non_min_slots=[r['slot'] for r in priced if r['gap']],
            forced=sum(t['best']<min(t['split_one_lb'],t['split_many_lb'],t['defect_lb']) for t in priced),
            rebate_zero_true_optima=sum(t['h']==0 for t in discount),
            rebate_minima={str(k):v for k,v in sorted(Counter(r['lower'] for r in discount).items())}),
        changes_rejected=extra)


def rebuild_all():
    gates()
    rows=read_lines('moves.jsonl')
    states,locks=verify_batch(rows,read_lines('states.jsonl'),len(schedule()))
    for name,digest in DIGESTS.items():
        require(sha256((ROOT/name).read_bytes()).hexdigest()==digest,'source changed '+name)
    extra=mutations(rows,states)
    verify('states.jsonl',lines(states))
    verify('calibration.jsonl',lines(calibration()))
    for g in range(1,5):
        verify('lock%d.jsonl'%g,lines(stage_locks(states,g)))
    tables=dict(cycles=continuity(states,locks),mass=damage(states,locks),
                reversal=reversal(states,locks),checks=per_seat(rows,states,locks),
                omissions=list(probes(states,locks)),residue=list(residue(rows,states,locks)),
                incentives=list(incentives(states,locks)),rebate=list(rebate(states,locks)))
    for name,data in tables.items():
        verify(name+'.jsonl',lines(data))
    fixed_runs=list(fixed(rows,states,locks))
    verify('fixed.jsonl',lines(fixed_runs))
    for direction in ('FW','WF'):
        group=[r for r in fixed_runs if r['direction']==direction]
        require(len(group)==4 and sum(r['good'] for r in group)==9 and
                sum(len(r['wrong_same_size']) for r in group)==8,'fixed operations')
    return summarize(rows,states,locks,*tables.values(),extra)


def render(summary):
    return json.dumps(summary,ensure_ascii=False,indent=2)+'\n'


if __name__=='__main__':
    result=rebuild_all()
    verify('summary.json',render(result))
    print(result['status'],result['returned'],'returned',result['sealed'],'sealed')
    print(result['totals'])
    print(result['finding'])
    print('Verified raw records, assignments, 4 locks, costs, experiments and summary.')
    print(result['changes_rejected'],'negative controls rejected.')
