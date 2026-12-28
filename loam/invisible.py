"""Eight legal counterfactual actions with the same four visible consequences."""
from itertools import product
from . import book, check, world, surface


def offspring(picks, seed=21):
    return tuple(tuple(world.field(seed,1,a,picks)) for a in world.ARMS)


def pair(order,picks):
    s=set(picks)
    if len(s)<18 or len(s)>50:
        raise ValueError('special check is only for 18 to 50 openings')
    return tuple(tuple(sorted(i for i in [j for j in order if (j in s)==mark][:18]))
                 for mark in (True,False))


def audit(h):
    row=h['22-F0']
    choices=row['answer']['picks']
    env=offspring(choices)
    order=world.rain(21,1)
    assert pair(order,choices)==env[:2]
    assert all(h['22-'+arm+'1']['view']['fruit']==list(ground)
               for arm,ground in zip(world.ARMS,env,strict=True))
    silent=[i for i in range(100) if offspring(set(choices)^{i})==env]
    variants=[]
    for remove0, remove42, add2 in product((0,1),repeat=3):
        code='(x+2*y)%5==0'+' and x+y>0'*remove0+' and x+10*y!=42'*remove42+' or x+10*y==2'*add2
        a=check.independent(code,row['view'])
        k,m,answer=surface.step(row['view'],['end',code])
        assert k=='take' and answer['picks']==a['picks'] and answer['score']==a['score']
        assert offspring(a['picks'])==env and pair(order,a['picks'])==env[:2]
        variants.append(a)
    assert len({tuple(v['picks']) for v in variants})==8
    a,b=variants[0],variants[5]
    assert (len(a['picks']),a['n'],a['score'])==(len(b['picks']),b['n'],b['score'])
    changed=[s+1 for s in range(world.BLOCKS)
             if pair(world.rain(s,1),a['picks'])!=pair(world.rain(s,1),b['picks'])]
    return dict(silent=silent,variants=variants,other_weather_distinguishes=changed)


if __name__=='__main__':
    r=audit(book.replay())
    print('one-cell flips with unchanged crops',r['silent'])
    for v in r['variants']:
        print(v['expr'],len(v['picks']),v['n'],v['score'])
    print('other weather differentiates',len(r['other_weather_distinguishes']), 'of',world.BLOCKS-1)
