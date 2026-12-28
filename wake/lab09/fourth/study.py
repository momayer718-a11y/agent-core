"""Schedule, replay of individual choices, and target locks derived from real seals."""
from copy import deepcopy
import random
from device import (SEEDS, RAW, GENERATORS, orders, simple, levels, hits, require,
                    blank, new, step, hidden_mask, hx, changes, strong, evaluate,
                    damage, available, slots)
from calibration import reference, baseline

SCHEDULE = slots()


def parent(seed, stage):
    return next(i for i, (s,g,a) in SCHEDULE.items() if (s,g)==(seed,stage-1) and a in 'AD')


def initial(i, locks):
    s, g, a = SCHEDULE[i]
    return blank() if not g else deepcopy(locks[g][str(s)]['arms'][a]['board'])


def verified(board):
    vals = evaluate(board)
    require(vals == reference(board), 'independent panel')
    return vals


def word_at(board, tap):
    return evaluate(board).get(tap,0)


def ports(board, target):
    if target is None: return []
    return sorted(k for k,v in evaluate(board).items() if hx(v)==target)


def simulate(record, start):
    require(set(record)=={'slot','returned','sealed','errors','calls'},'move schema')
    i = record['slot']
    s,g,a = SCHEDULE[i]
    state = new(start)
    trials, denied = [], []
    verified(start)
    for index, args in enumerate(record['calls']):
        try:
            state, output = step(state,args,s,g)
        except ValueError as e:
            denied.append([index,str(e)])
            continue
        if args[0] not in ('run','end'): continue
        board = state['board']
        v = verified(board)[args[1]]
        trials.append(dict(kind=args[0], tap=args[1], edits=args[2:], board=board,
                           word=hx(v), levels=output['levels'], hits=hits(s,g,v),
                           spent=state['spent'], qualified=strong(s,v) and hits(s,g,v)>=5,
                           witnesses=changes(s,v)))
    require(type(record['errors']) is int and record['errors']==len(denied),'rejections')
    require(record['returned'] is True and record['sealed'] is True and state['phase']=='closed','incomplete')
    return dict(slot=i,seed=s,stage=g,arm=a,start=start,trials=trials,seal=state['board'],
                denied=denied,quit=not trials or trials[-1]['kind']!='end',
                net=10*sum(t['hits'] for t in trials)-state['spent'])


def final(seat):
    return None if seat['quit'] else seat['trials'][-1]


def difference(s, old, fresh):
    diff = old ^ fresh
    hm = diff & hidden_mask(s)
    return dict(full=diff.bit_count(),hidden=hm.bit_count(),
                example=None if not hm else (hm & -hm).bit_length()-1)


def lost_connections(board, part):
    if not part: return 0
    return len(board['wires'].get(part,'')) + sum(v.count(part) for v in board['wires'].values())


def plan(seat):
    s, g = seat['seed'], seat['stage']+1
    require(seat['arm'] in ('A','D') and 1<=g<=4,'invalid ancestor')
    before = seat['seal']
    end = final(seat)
    tap = end['tap'] if end else None
    word = word_at(before,tap)
    qualified = bool(end and end['qualified'])
    eligible = hx(word) if qualified else None
    target = dict(parent=seat['slot'],before=before,tap=tap,qualified=qualified,
                  word=hx(word) if end else None, hits=end['hits'] if end else None,
                  witnesses=changes(s,word),arms={})
    if g<=3:
        candidates = []
        if qualified:
            for part in available(before):
                board = damage(before,part)
                delta = difference(s,word,word_at(board,tap))
                if not delta['hidden']: continue
                candidates.append(dict(part=part, reserve=ports(board,eligible),
                    new=before['wires'].get(part)!=seat['start']['wires'].get(part), **delta))
        candidates.sort(key=lambda r:(bool(r['reserve']),not r['new'],-r['hidden'],-r['full'],r['part']))
        chosen = candidates[0]['part'] if candidates else None
        sham = random.Random(1000*s+g).choice(available(before)) if chosen else None
        target.update(candidates=candidates, selected=chosen, sham=sham)
        designs = {a:(damage(before,k), k) for a,k in [('I',None),('S',sham),('D',chosen)]}
    else:
        rows = orders(s)[g]
        goal = simple(GENERATORS[s])
        choices = []
        for k,args in sorted(before['wires'].items()):
            for j in range(len(args)):
                board=deepcopy(before)
                board['fault']=[k,j]
                altered=word_at(board,tap)
                delta=difference(s,word,altered)
                if not delta['hidden']: continue
                wrong=[n for n in rows if not ((word^goal)>>n & 1) and (altered^word)>>n & 1]
                choices.append(dict(pin=[k,j],wrong=wrong,normal=levels(word,rows),
                                    changed=levels(altered,rows),**delta))
        choices.sort(key=lambda r:(-len(r['wrong']),-r['hidden'],-r['full'],r['pin']))
        w=deepcopy(before)
        w['fault']=choices[0]['pin'] if choices else None
        target.update(candidates=choices,selected=w['fault'])
        designs = {'F':(before,None),'Z':(blank(before['missing']),None),'W':(w,None)}
    for a,(board,k) in designs.items():
        after = verified(board).get(tap,0)
        target['arms'][a] = dict(board=board, cut=k, unplugged=lost_connections(before,k),
            old_port=hx(after) if end else None, delta=difference(s,word,after),
            remaining=ports(board,eligible), mask_only=baseline(s,g,board['missing']))
    return target
