"""Independent tabulation from the declared menus. No imports from the simulator."""
import csv
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Tank, Q/E, U/N, goals, cup trend, target, J/K and order
SPEC = {
    401: (13, (4,8), (1,3), (7,9), (5,6), 20, (5,9), 'JK'),
    402: (16, (11,5), (2,5), (13,10), (9,8), 26, (7,13), 'KJ'),
    403: (14, (3,8), (2,4), (10,7), (8,9), 26, (11,6), 'JK'),
    404: (15, (9,6), (1,2), (8,10), (7,6), 21, (9,6), 'KJ'),
}


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    with (ROOT/name).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def audit_space():
    sources, cases = read('first.csv'), read('possible.csv')
    seen = set()
    for r in sources:
        i = int(r['source'])-1
        s = 401 + i//2
        tank, mains, extra, goals, *_ = SPEC[s]
        x, y = r['path']
        a, b = mains['QE'.index(x)], extra['UN'.index(y)]
        goal = goals[i%2]
        nearest = min(abs(goal-a-t) for t in extra)
        err = abs(goal-a-b)
        ensure((s, goal, a+b, tank-a, 2+err, nearest, err-nearest) ==
               tuple(int(r[k]) for k in ('seed','goal','cup','q','cost','first_regret','second_regret')),
               'source arithmetic')
        seen.add((i,x,y))
    ensure(len(sources) == 32 and seen == set(product(range(8),'QE','UN')), 'source coverage')
    seen.clear()
    for r in cases:
        s, q, other, view = [int(r[k]) for k in ('seed','q','other','read')]
        arm, key = r['arm'], r['key']
        tank, mains, extra, goals, (old,p), t, doses, menu = SPEC[s]
        final = p + q + doses['JK'.index(key)]
        best = 'JK'[doses.index(t-p-q)]
        ensure(doses[0] != doses[1] and old != p, 'no decision contrast')
        after = str(other if arm == 'swap' else q)
        pre = '' if arm == 'late' else after
        ensure((pre, pre if view else '', after, best) ==
               tuple(r[k] for k in ('before','numeric','after','best')), 'readout')
        ensure((t,final,1+abs(t-final),abs(t-final)) ==
               tuple(int(r[k]) for k in ('goal','end','cost','regret')), 'delivery')
        seen.add((s,q,other,arm,view,key))
    expected = set()
    for s,(tank,mains,*_) in SPEC.items():
        qset = [tank-x for x in mains]
        expected.update(product([s],qset,qset,('early','late','swap'),range(2),'JK'))
    ensure(seen == expected and len(cases) == 192, 'successor coverage')
    return len(sources), len(cases)


def audit_visits():
    from random import Random
    rows = read('visits.csv')
    ensure(len(rows)==32 and [int(r['slot']) for r in rows]==list(range(1,33)), 'visit order')
    choices = read('decisions.csv')
    ensure(len(choices)==24, 'decision count')
    remainders = []
    counts = {}
    for idx,r in enumerate(rows[:8]):
        seed = 401 + idx//2
        tank, mains, extra, goals, *_ = SPEC[seed]
        take, add = r['commands']
        x, y = mains['QE'.index(take)], extra['UN'.index(add)]
        goal = goals[idx%2]
        ensure((tank,goal,x+y,tank-x,2+abs(goal-x-y)) ==
               tuple(int(r[k]) for k in ('opening','target','end','residue','cost')), 'first result')
        remainders.append(tank-x)
    for i,q in enumerate(remainders):
        s = 401+i//2
        _, _, _, _, (_,p), target, doses, _ = SPEC[s]
        schedule = ['early','late','swap']
        Random(8082+i).shuffle(schedule)
        for index,arm in enumerate(schedule):
            pos = i*3+index
            r, item = rows[8+pos], choices[pos]
            ensure((int(r['source']),int(r['seed']),r['arm']) == (i+1,s,arm), 'assignment')
            indicated = remainders[i^1] if arm=='swap' else q
            expected = '' if arm=='late' else str(indicated)
            ensure((r['bar'],r['after'])==(expected,str(indicated)), 'observation')
            symbols = item['gauge'].replace(' ','')
            ensure(symbols == ('?'*16 if not expected else '■'*indicated+'□'*(16-indicated)),
                   'bar rendering')
            cmd = r['commands']
            ensure(cmd in ('J','K','MJ','MK'), 'operation')
            action = cmd[-1]
            final = p+q+doses['JK'.index(action)]
            loss = abs(final-target)
            best = 'JK'[doses.index(target-p-q)]
            ensure((q, target, final, 0, 1+loss, len(cmd)) ==
                   tuple(int(r[k]) for k in ('opening','target','end','residue','cost','calls')),
                   'physical copy')
            ensure((action,best,loss,abs(doses[0]-doses[1])-loss) ==
                   (item['choice'],item['best'],int(item['regret']),int(item['avoided'])),
                   'choice scores')
            total = counts.setdefault(arm,dict(n=0,correct=0,regret=0,query=0))
            total['n'] += 1
            total['correct'] += final == target
            total['regret'] += loss
            total['query'] += len(cmd)==2
    return counts


def audit_replays():
    trials = read('visits.csv')[8:]
    table = read('replays.csv')
    ensure(len(table)==120, 'tape count')
    for i,obs in enumerate(trials):
        s = 401+i//6
        _, _, _, _, (_,p), goal, doses, menu = SPEC[s]
        block = table[5*i:5*i+5]
        ensure([r['mode'] for r in block]==['early','late','swap','reference','empty'], 'tape modes')
        q = int(obs['opening'])
        for row, volume in zip(block, [q,q,q,{401:9,402:5,403:6,404:9}[s],0], strict=True):
            key = obs['commands'][-1]
            final = p+volume+doses['JK'.index(key)]
            best_error = min(abs(p+volume+d-goal) for d in doses)
            ensure((key,volume,final,abs(final-goal)+1,best_error+1) ==
                   (row['key'],int(row['q']),int(row['end']),int(row['cost']),int(row['min_cost'])),
                   'same key replay')
    return len(table)


if __name__ == '__main__':
    print('independent audit', audit_space(), audit_visits(), audit_replays())
