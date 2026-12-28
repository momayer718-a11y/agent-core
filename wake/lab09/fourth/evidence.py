"""Read-only counterfactuals. No edits or probes are sent back to visitors."""
from copy import deepcopy
import json
from device import (ROOT, SEEDS, GENERATORS, adjust, blank, dump, evaluate, hits, hx,
                    levels, orders, require, simple, changes, unseen, hidden_mask)
from study import (verified, difference, ports, parent, final, SCHEDULE)
from calibration import baseline, build


def apply_fixed(start, trials, skip=None):
    board = deepcopy(start)
    for j,t in enumerate(trials):
        edits = [cmd for k,cmd in enumerate(t['edits']) if (j,k)!=skip]
        try:
            board = adjust(board,edits)
        except ValueError as exc:
            return {'invalid':str(exc)}
    return hx(verified(board)[trials[-1]['tap']])


def compare(seed, original, result):
    a,b = int(original,16),int(result,16)
    old = changes(seed,a)
    new = changes(seed,b)
    before = {(p,x,y,v) for p,w in old.items() for x,y,v in w}
    after = {(p,x,y,v) for p,w in new.items() for x,y,v in w}
    divergent = [n for n in unseen(seed) if (a^b)>>n & 1]
    return dict(**difference(seed,a,b), old_pairs=len(before), new_pairs=len(after),
                signed_retained=len(before & after), shared_inputs=sorted(set(old)&set(new)),
                counterexample=([divergent[0],levels(a,[divergent[0]]),levels(b,[divergent[0]])]
                                if divergent else None))


def analysis(seats, locks):
    results={}
    for i,seat in seats.items():
        s,g,a = SCHEDULE[i]
        start=seat['start']
        ancestors = [seats[parent(s,g0)] for g0 in range(1,g+1)]
        prior = {str(r['slot']):final(r)['word'] for r in ancestors
                 if final(r) and final(r)['qualified']}
        lock = locks[g][str(s)] if g else None
        old = lock['word'] if lock and lock['qualified'] else None
        intact = ports(start,old)
        cleared = blank(start['missing'],start['fault'])
        normal = dict(start,fault=None)
        normal_clear = blank(start['missing'])
        anchor = prior.get(str(parent(s,1)))
        opportunity=hits(s,g,int(old,16)) if old else None
        base = baseline(s,g,start['missing'])['best']
        out = dict(seed=s,stage=g,arm=a,prior=prior,previous=old,available=intact,
                   original_endpoints=ports(start,anchor),old_hits=opportunity,
                   mask_baseline=base, trials=[])
        if g and g<4 and old:
            repair = build(int(old,16),start['missing'])
            if repair:
                made = adjust(start,repair['edits'])
                require(hx(verified(made)[repair['tap']])==old,'construction')
            out['construction']=repair
        for j,t in enumerate(seat['trials']):
            seq = seat['trials'][:j+1]
            word,tap = t['word'],t['tap']
            undo = hx(evaluate(start)[tap])
            actual = apply_fixed(start,seq)
            require(actual==word, 'fixed commands')
            empty = apply_fixed(cleared,seq)
            healthy = apply_fixed(normal,seq)
            clean_healthy = apply_fixed(normal_clear,seq)
            require(all(isinstance(v,str) for v in [empty,healthy,clean_healthy]),'invalid counterfactual')
            ablations=[]
            for r,trial in enumerate(seq):
                for pos,cmd in enumerate(trial['edits']):
                    val=apply_fixed(start,seq,(r,pos))
                    ablations.append(dict(at=[r,pos],cmd=cmd,word=val))
            earlier = [k for k,v in prior.items() if v==word]
            normal_hits = hits(s,g,int(healthy,16))
            active = bool(old and not intact and word==old and undo!=old)
            match = dict(kind=t['kind'], tap=tap, word=word, hits=t['hits'], spent=t['spent'],
                no_actions=undo, remove_one=ablations, same_mask_empty=empty, normal=healthy,
                normal_empty=clean_healthy, normal_hits=normal_hits,
                history_required=(word!=empty), normal_history_required=(healthy!=clean_healthy),
                active_rebuild=active, active_needs_history=active and empty!=old,
                exact_old=bool(old and word==old), exact_A=bool(anchor and word==anchor),
                older_matches=earlier, preserves_old_ports=ports(t['board'],old),
                mask_baseline_match=bool(base and word==base['word']),
                comparison=compare(s,old,word) if old else None)
            match['reuse']=bool(j==0 and old and healthy==old and normal_hits>=5 and clean_healthy!=old)
            if a=='W':
                predicted=lock['candidates'][0]['wrong'] if lock['candidates'] else []
                goal=simple(GENERATORS[s])
                norm,real=int(healthy,16),int(word,16)
                wrong=[n for n in orders(s)[g] if not ((norm^goal)>>n & 1) and (norm^real)>>n & 1]
                match['fault_check']=dict(expected=predicted, new_errors=wrong,
                    overlap=[v for v in predicted if v in wrong], kept_old=healthy==old,
                    right_on_expected=[n for n in predicted if not ((real^goal)>>n & 1)])
            out['trials'].append(match)
        results[str(i)]=out
    return results


def collect(data):
    def subset(arm):
        return [r for r in data.values() if r['arm']==arm]
    arms={}
    for a in 'AISDFZW':
        rows=subset(a)
        before=[r['trials'][0] for r in rows if r['trials']]
        after=[r['trials'][-1] for r in rows if r['trials'] and r['trials'][-1]['kind']=='end']
        def totals(ts):
            return dict(n=len(ts),perfect=sum(t['hits']==6 for t in ts),
                        adjustments=sum(t['spent'] for t in ts),
                        **{k:sum(t[k] for t in ts) for k in ('exact_old','exact_A','active_rebuild',
                            'active_needs_history','history_required','reuse','mask_baseline_match')})
        arms[a]=dict(n=len(rows),eligible=sum(r['previous'] is not None for r in rows),
                     exact_opportunity=sum(r['old_hits']==6 for r in rows),
                     starts_intact=sum(bool(r['available']) for r in rows),
                     first=totals(before),last=totals(after))
    lines = {}
    for s in SEEDS:
        rows = sorted((r for r in subset('D') if r['seed']==s),key=lambda r:r['stage'])
        flags=[bool(r['trials'] and r['trials'][-1]['kind']=='end' and
                    r['trials'][-1]['active_rebuild']) for r in rows]
        lines[str(s)] = dict(series=flags,pairs=sum(p and q for p,q in zip(flags,flags[1:])),
            triple=all(flags),kept_A=all(r['trials'] and r['trials'][-1]['exact_A'] for r in rows))
    return dict(arms=arms,lines=lines)


def from_disk():
    seats={r['slot']:r for r in map(json.loads,(ROOT/'seats.jsonl').read_text().splitlines())}
    locks={i:json.loads((ROOT/f'lock{i}.json').read_text()) for i in range(1,5)}
    return analysis(seats,locks)


if __name__=='__main__':
    data=from_disk()
    summary=collect(data)
    for k,r in summary['arms'].items():
        print(k,r['starts_intact'],r['exact_opportunity'],r['first'],r['last']['adjustments'])
    for i,r in data.items():
        if r['arm']=='D':
            t=r['trials'][-1]
            print(i,r['old_hits'],r['construction']['edits'],t['comparison'])
        if r['arm']=='W':
            print(i,[t['fault_check'] for t in r['trials']])
        for t in r['trials']:
            if any(r['prior'][k]!=r['previous'] for k in t['older_matches']):
                print('recurrence',i,t['kind'],t['older_matches'])
    dump(ROOT/'counterfactual.json',data)
    dump(ROOT/'counts.json',summary)
