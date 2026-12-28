"""What can be learned from the two crops even with a perfect record of the rain?"""
from dataclasses import dataclass
from itertools import product
import math
from . import book, check, surface, world


@dataclass(frozen=True)
class Partition:
    on: frozenset
    off: frozenset
    free: frozenset
    cap: int

    def totals(self, actual, fruit):
        size = len(self.free)
        eligible = size if size<=self.cap-len(self.on) else self.cap-len(self.on)
        hits = len(self.free & fruit)
        took = len(self.free & actual)
        used = len(self.free & actual & fruit)
        return (sum(math.comb(size,k) for k in range(eligible+1)),
                math.comb(size,took),
                math.comb(hits,used)*math.comb(size-hits,took-used))


def recover(order, positive, negative, per=18, cap=50):
    # For a small harvest, the positive line is padded with the earliest non-open sites.
    positive,negative=map(frozenset,(positive,negative))
    sites=frozenset(order)
    if not (len(positive)==len(negative)==per and len(sites)==len(order) and cap<=len(sites)-per
            and positive|negative<=sites):
        raise ValueError('incompatible domain')
    if positive & negative:
        on=positive-negative
        off=sites-on
        free=frozenset()
    else:
        last_p=max(order.index(i) for i in positive)
        last_d=max(order.index(i) for i in negative)
        prefix=frozenset(order[:1+max(last_p,last_d)])
        on=positive if last_p>last_d else prefix-negative
        off=prefix-on
        free=sites-prefix
    if len(on)>cap:
        raise ValueError('over capacity')
    if len(on)==cap:
        off,free=off|free,frozenset()
    if crops(order,on,per)!=(positive,negative):
        raise ValueError('impossible pair')
    return Partition(on,off,free,cap)


def crops(order, opened, per):
    inside=[i for i in order if i in opened]
    outside=[i for i in order if i not in opened]
    return frozenset((inside+outside)[:per]),frozenset(outside[:per])


def witness(v,code,possible,order):
    if not code:
        return None
    r=check.independent(code,v)
    old=set(r['picks'])
    fruit=set(v['fruit'])
    # Seek a literal, submittable one-for-one exchange, not just an arbitrary bit vector.
    for drop,add in product(sorted(possible&old),sorted(possible-old)):
        if (drop in fruit)!=(add in fruit):
            continue
        candidate=f'({code}) and x+10*y!={drop} or x+10*y=={add}'
        if len(candidate)>60:
            continue
        other=check.independent(candidate,v)
        status,_,out=surface.step(v,['end',candidate])
        a=set(other['picks'])
        assert status=='take' and out['picks']==other['picks']
        assert len(a)==len(old) and old-a=={drop} and a-old=={add}
        assert other['n']==r['n'] and other['score']==r['score']
        assert crops(order,old,18)==crops(order,a,18)
        return (drop,add,candidate)
    return None


def measure(h,s):
    k=world.key(s,0,'F')
    r=h[k]
    opened=set(r['answer']['picks'])
    order=world.rain(s,1)
    p,d=(h[world.key(s,1,arm)]['view']['fruit'] for arm in 'PD')
    partition=recover(order,p,d)
    assert partition.on<=opened and not partition.off&opened
    observed=crops(order,opened,18)
    # Validate all single-site interventions that respect the cap.
    for cell in range(100):
        new=opened^{cell}
        if len(new)<=50:
            assert (crops(order,new,18)==observed)==(cell in partition.free)
    sizes=partition.totals(opened,set(r['view']['fruit']))
    alternative=witness(r['view'],r['info']['end'],partition.free,order)
    return dict(seed=s+1,area=len(opened),n=len(partition.free),unseen=len(partition.free&opened),
                counts=sizes,alternative=alternative)


def report(h):
    return [measure(h,s) for s in range(world.BLOCKS) if all(
            world.key(s,1,a) in h for a in 'PD')]


if __name__=='__main__':
    results=report(book.replay())
    for x in results:
        print(x['seed'],x['area'],x['n'],*x['counts'],x['alternative'] or '')
    print('same area and score',sum(r['counts'][2]>1 for r in results),
          'literal witnesses',sum(bool(r['alternative']) for r in results),'of',len(results))
