"""Run from a clean archive. Only Python standard library and this directory are used."""
from copy import deepcopy
import hashlib
import json
from calibration import calibrate
from device import ROOT, SEEDS, require
from study import SCHEDULE, simulate, initial, parent, plan
from evidence import analysis, collect
from opportunity import diagnose
from fragments import check_segments
from independent import check

MOVE_DIGEST = '1ce5b225b452c8870bd6df46c01e2794157538e6585ed8812c63ccfb910bdae1'


def unique(pairs):
    data = dict(pairs)
    require(len(data)==len(pairs),'duplicate key')
    return data


def parse(text):
    return json.loads(text,object_pairs_hook=unique)


def read(name):
    return parse((ROOT/name).read_text())


def same(a,b,label):
    require(json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False),label)


def validate(moves):
    require(len(moves)==39,'slot count')
    ids=[m['slot'] for m in moves]
    require(all(type(i) is int for i in ids) and len(set(ids))==39,'duplicate slot')
    require(ids==list(range(1,40)),'slot order')
    for row in moves:
        require(row['returned'] is True and row['sealed'] is True,'receipt')


def rebuild(moves, locks):
    validate(moves)
    seats={}
    for r in moves:
        i=r['slot']
        s,g,a=SCHEDULE[i]
        if g:
            previous=seats[parent(s,g)]
            same(plan(previous),locks[g][str(s)],'target lock')
        seats[i]=simulate(r,initial(i,locks))
    return seats


def refuse(fn, reason):
    try:
        fn()
    except ValueError as exc:
        require(str(exc)==reason,'wrong rejection '+str(exc))
        return reason
    raise ValueError('accepted '+reason)


def negative(moves, locks, seats, raw):
    bad=deepcopy(moves)
    bad[6]['sealed']=False
    altered=deepcopy(moves)
    altered[0]['calls'][1][-1]='Aad'  # Same local answers, different unseen function.
    forged=simulate(altered[0],initial(1,locks))
    require(forged['trials'][0]['levels']==seats[1]['trials'][0]['levels'] and
            forged['trials'][0]['word']!=seats[1]['trials'][0]['word'],'weak control')
    wrong=deepcopy(locks)
    wrong[2]['227']['selected']='E'
    revoked=deepcopy(moves[0])
    revoked['calls'].append(['run','A'])
    overload=deepcopy(moves[0])
    overload['calls'][1]=['run','A','Aaf','Ocd','Xab','Ede','Nfe','Rcd']
    invalid=deepcopy(moves[0])
    invalid['calls'][1]=['run','A','AOf','OAd']
    tamper=deepcopy(seats[1])
    tamper['trials'][0]['levels']='111111'
    return [
        refuse(lambda: validate(moves[:-1]),'slot count'),
        refuse(lambda: validate(moves[:-1]+[moves[0]]),'duplicate slot'),
        refuse(lambda: validate([moves[1],moves[0],*moves[2:]]),'slot order'),
        refuse(lambda: validate(bad),'receipt'),
        refuse(lambda: rebuild(altered,locks),'target lock'),
        refuse(lambda: rebuild(moves,wrong),'target lock'),
        refuse(lambda: simulate(revoked,initial(1,locks)),'rejections'),
        refuse(lambda: simulate(overload,initial(1,locks)),'rejections'),
        refuse(lambda: simulate(invalid,initial(1,locks)),'rejections'),
        refuse(lambda: same(tamper,seats[1],'changed feedback'),'changed feedback'),
        refuse(lambda: digest(raw+' '),'moves digest'),
        refuse(lambda: parse('{"x":1,"x":2}'),'duplicate key')]


def digest(text):
    require(hashlib.sha256(text.encode()).hexdigest()==MOVE_DIGEST,'moves digest')


def verify():
    cal=calibrate()
    same(cal,read('calibration.json'),'calibration')
    raw=(ROOT/'moves.jsonl').read_text()
    moves=[parse(s) for s in raw.splitlines()]
    locks={g:read(f'lock{g}.json') for g in range(1,5)}
    for event in locks.values():
        require(set(event)==set(map(str,SEEDS)),'lock coverage')
    seats=rebuild(moves,locks)
    same(list(seats.values()),[parse(s) for s in (ROOT/'seats.jsonl').read_text().splitlines()],'seats')
    digest(raw)
    evidence=analysis(seats,locks)
    counts=collect(evidence)
    opportunities=diagnose(seats,locks)
    fragments=check_segments(seats)
    for name,obj in [('counterfactual',evidence),('counts',counts),('opportunity',opportunities),
                     ('fragments',fragments)]:
        same(obj,read(name+'.json'),name)
    direct=check(moves,seats,locks,cal,counts)
    tests=negative(moves,locks,seats,raw)
    print('seats',len(seats),'calls',sum(len(r['calls']) for r in moves),'diagnostic',direct)
    print('D lineages',counts['lines'])
    print('rejected',len(tests),tests)
    return moves,counts,evidence,opportunities,fragments,tests


if __name__=='__main__':
    verify()
    print('PASS')
