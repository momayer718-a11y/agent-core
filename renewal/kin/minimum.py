"""Exact minimum for the specified two-person exchange. No assumption on syntax in lower bound."""
import sys

from ..breath import pages as prior, check as prior_check
from . import conserved, world as w
from .surface import dump,require

PAIR = {6:'y!=7 and 3<y<10 or y//2==5 and(x>4 or x<2)or y%2<1 and x>7',
        7:'(y<6 or y==12)and(y%2 or x<8 or y==4)or y//2==5 and 1<x<5'}


def proof():
    example = conserved.check(PAIR)
    h = prior.replay()
    old = [set(h[k]['answer']['picks']) for k in example['sources']]
    s,t,u,y = old[4:]
    require(example['roles'][4:]=='STUY' and all(len(c)==70 for c in (s,t,u,y)),'margins')
    fruit = set().union(*(set(h[k]['view']['fruit']) for k in example['sources'][6:]))
    movable = (u^y)-fruit
    # A 70/70 pair is adjacent exactly at intersection >=40.
    least_loss = len(u&s)-39
    least_gain = len(y&t)-39
    require(least_loss==least_gain==11,'wrong margin to escape')
    # At most this many cells can leave the U-S overlap without also losing a U-T hit.
    capacity = (u&s&movable)-t
    lower = least_gain+max(0,least_loss-len(capacity))
    require(lower==len(example['from_first'])==len(example['from_second'])==14,'bound not attained')
    after = [set(prior_check.picks(expr,14)) for expr in PAIR.values()]
    overlap = [[len(i&j) for j in (s,t)] for i in (u,y,*after)]
    require(overlap==[[50,30],[30,50],[39,41],[41,39]],'incorrect witness')
    example.update(lower=lower,capacity=sorted(capacity),overlaps=overlap,movable=sorted(movable))
    return example


if __name__=='__main__':
    data = proof()
    path=w.HERE/'minimum.json'
    if '--write' in sys.argv:
        path.write_text(dump(data)+'\n')
    else:
        require(path.read_text()==dump(data)+'\n','different minimum certificate')
    print(data['lower'],data['capacity'],data['overlaps'])
