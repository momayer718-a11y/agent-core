"""Evaluate a small post-hoc family; never a substitute for a visit."""
from collections import Counter
from . import world as w


def candidates():
    for m in range(2,11):
        for slope in range(m):
            for b in range(m):
                yield frozenset(i for i in range(100) if (i%10+slope*(i//10))%m==b)


BANK=list(candidates())


def score(opened, fruit, cost):
    n=len(opened & fruit)
    return n*11-len(opened) if cost else n


def diagnose(c):
    f,_,_=w.source()
    target=w.shift(f,c['dx']) if c['arm']=='T' else f
    v=w.check_field(c)
    fruit=set(v['fruit'])
    scores=[score(p,fruit,c['cost']) for p in BANK]
    val=score(target,fruit,c['cost'])
    return dict(covered=len(fruit&target),full=int(fruit<=target),
                family_covers=sum(fruit<=p for p in BANK),best=int(val==max(scores)),
                only_best=int(val==max(scores) and scores.count(val)==1),
                deficit=max(scores)-val, headroom=18*(10 if c['cost'] else 1)-val)


def totals():
    result={}
    for c in w.schedule():
        key=(c['arm'],c['cost'])
        result.setdefault(key,Counter()).update(diagnose(c),n=1)
    return result


if __name__=='__main__':
    print('programs',len(BANK),'supports',len(set(BANK)))
    for (arm,cost),x in sorted(totals().items()):
        print(arm,cost,*[x[k] for k in ('n','covered','full','family_covers','best','only_best','deficit','headroom')])
