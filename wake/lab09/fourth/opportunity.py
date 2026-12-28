"""Post hoc cost and mask controls. Enumerate all single edits, without exposing plans to visitors."""
from itertools import combinations, product
from functools import lru_cache
import json
from device import (ROOT, PARTS, PINS, ALL, RAW, blank, available, evaluate, adjust, hits,
                    hx, orders, simple, GENERATORS, require, dump)
from calibration import solutions, baseline, build
from study import verified


def one_edit(board, seed, stage, previous):
    target = int(previous,16)
    todo = available(board)
    init = evaluate(board)
    sources = list(init)
    perfect = {v for v in init.values() if hits(seed,stage,v)==6}
    old = target in init.values()
    result = dict(available=old,free_hits=len(perfect),legal=0,perfect_changes=0,restore_changes=0)
    ideal = simple(GENERATORS[seed])
    mask = sum(1<<x for x in orders(seed)[stage])
    for gate in todo:
        inputs = ['-'] + [''.join(p) for p in product(sources,repeat=1 if gate=='T' else 2)]
        for args in inputs:
            if board['wires'].get(gate,'-') == args: continue
            try:
                updated = adjust(board,[gate+args])
            except ValueError as e:
                require(str(e)=='cycle','invalid enumeration')
                continue
            result['legal']+=1
            bits = evaluate(updated)
            fits = {v for v in bits.values() if not (v^ideal)&mask}
            perfect.update(fits)
            result['perfect_changes']+=int(bool(fits))
            if target in bits.values():
                result['restore_changes']+=1
                if 'example' not in result:
                    result['example']=[gate+args, next(k for k,v in bits.items() if v==target)]
                    require(verified(updated)==bits,'example')
    result['perfect_functions_within_one']=len(perfect)
    return result


@lru_cache(None)
def mask_prior(s,g,missing):
    # This program sees only today's examples and which types remain.
    plans=[build(w,missing) for w in solutions(s,g)]
    require(all(plans),'tree coverage')
    minimum=min(len(p['edits']) for p in plans)
    winners=sorted(p['word'] for p in plans if len(p['edits'])==minimum)
    return dict(cost=minimum, choices=winners, selected=baseline(s,g,missing)['best']['word'])


def compare_masks(s,g,missing):
    actual=mask_prior(s,g,missing)
    whole=mask_prior(s,g,'')
    variants=[mask_prior(s,g,''.join(c)) for c in combinations(PARTS,len(missing))]
    return dict(whole=whole,actual=actual,equal_size=len(variants),
                same_choice=sum(r['selected']==actual['selected'] for r in variants),
                unique_cheapest=sum(len(r['choices'])==1 for r in variants),
                alternative_selections=len({r['selected'] for r in variants}))


def min_cost(one, key, bound):
    if one['available' if key=='old' else 'free_hits']: return 0
    if one['restore_changes' if key=='old' else 'perfect_changes']: return 1
    require(bound==2,'no tight two-edit upper bound')
    return 2


def diagnose(seats, locks):
    out={}
    for i,r in seats.items():
        if r['arm']!='D': continue
        s,g,b=r['seed'],r['stage'],r['start']
        lock=locks[g][str(s)]
        previous=lock['word']
        m=b['missing']
        old_hits=hits(s,g,int(previous,16))
        vac=blank(m)
        mask=compare_masks(s,g,m)
        solution=baseline(s,g,m)['best']
        restore=build(int(previous,16),m)
        for board in (b,vac):
            for program in (solution,restore):
                after=adjust(board,program['edits'])
                require(hx(verified(after)[program['tap']])==program['word'],'upper bound')
        full=one_edit(b,s,g,previous)
        empty=one_edit(vac,s,g,previous) if b!=vac else full
        costs={}
        for k,t in [('actual',full),('empty',empty)]:
            recreate=min_cost(t,'old',len(restore['edits']))
            solve=min_cost(t,'task',len(solution['edits']))
            costs[k]=dict(restore=recreate, solve=solve, net_gap=20*(6-old_hits)+recreate-solve)
        primary=r['trials'][0]['word']
        out[str(i)] = dict(seed=s,stage=g,prior_hits=old_hits,actual=full,empty=empty,costs=costs,
            mask=mask,primary=primary,
            chosen_by_mask_only=primary==mask['actual']['selected'],
            cheapest_in_class=primary in mask['actual']['choices'],
            old_in_cheapest=previous in mask['actual']['choices'],
            equally_good=costs['actual']['net_gap']==0,
            gates_before=len(PARTS)-len(lock['before']['missing']),
            active_cuts=len(lock['candidates']),
            complete_cuts=sum(not w['reserve'] for w in lock['candidates']),
            sham_same=lock['sham']==lock['selected'])
    return out


if __name__=='__main__':
    seats={r['slot']:r for r in map(json.loads,(ROOT/'seats.jsonl').read_text().splitlines())}
    locks={i:json.loads((ROOT/f'lock{i}.json').read_text()) for i in range(1,5)}
    data=diagnose(seats,locks)
    for k,r in data.items():
        print(k, r['prior_hits'], r['costs'], r['actual']['perfect_functions_within_one'],
              r['mask']['whole']['selected']!=r['mask']['actual']['selected'],
              len(r['mask']['actual']['choices']), r['chosen_by_mask_only'],r['cheapest_in_class'],
              r['old_in_cheapest'],r['complete_cuts'],r['gates_before'])
    dump(ROOT/'opportunity.json',data)
