"""One-step interventions on the ground only. No counterfactual visitor is fabricated."""
from math import comb
from . import metrics as m, verify
from .surface import require


def plate(order,openings,n=18):
    valid = [p for p in order if p not in openings]
    require(len(valid)>=n,'limited weather')
    return frozenset(valid[:n])


def transition(order,a,b,n=18):
    """The two first-n lists agree iff the first n of their union are available on both."""
    domain = set(order)
    require(len(order)==len(domain) and a<=domain and b<=domain,'bad universe')
    f,g = (plate(order,y,n) for y in (a,b))
    common = domain-(a|b)
    either = domain-(a&b)
    same_orders, orders = comb(len(common),n), comb(len(either),n)
    rank = next((j for j,i in enumerate((i for i in order if i in either),1) if i in a^b),None)
    require((f==g)==(rank is None or rank>n),'cutoff mismatch')
    return dict(moved=len(f-g), differential_switches=len(a^b), first_rank=rank,
                available_both=len(common), available_either=len(either),
                p_same_numerator=same_orders, p_same_denominator=orders,
                p_same=round(same_orders/orders,10))


def minimal(order,a,b,n=18):
    """Only individual unequal switches may be cleared. Common openings are fixed."""
    rank = {p:j for j,p in enumerate(order)}
    require(len(rank)==len(order) and a<=rank.keys() and b<=rank.keys(),'universe')
    common,delta = a&b,a^b
    f,g = plate(order,a,n),plate(order,b,n)
    union_head = plate(order,common,n)
    erase = delta&union_head
    def prefix(y,other,fruits):
        end = max(rank[x] for x in fruits)
        return {p for p in y-other if rank[p]<end}
    keep_a,keep_b = prefix(a,b,f),prefix(b,a,g)
    require(plate(order,a-erase,n)==plate(order,b-erase,n)==union_head,'erasure')
    require(plate(order,common|keep_a,n)==f and plate(order,common|keep_b,n)==g,'reconstruction')
    require(erase<=keep_a|keep_b,'cuts')
    return dict(clear_to_merge=sorted(erase), keep_for_A=sorted(keep_a), keep_for_B=sorted(keep_b),
                only_A_fruit=sorted(f-g), only_B_fruit=sorted(g-f))


def ablate(order,rows):
    """Leave shared switches fixed, remove disagreement at both-dry or at other sites."""
    a,b = (m.mask(r)&m.SMALL for r in rows)
    f,g = map(m.fruit,rows)
    dry = (a^b)-(f|g)
    other = (a^b)-dry
    variants = dict(actual=(a,b), clear_dry=(a-dry,b-dry), clear_other=(a-other,b-other),
                    clear_all_differences=(a&b,a&b), own_hits_only=(a&f,b&g))
    ref = [plate(order,x) for x in (a,b)]
    results = {}
    for name,(x,y) in variants.items():
        u,v = plate(order,x),plate(order,y)
        results[name] = dict(moved=len(u-v), changed_each=[len(ref[0]-u),len(ref[1]-v)],
                             d=m.score(v)-m.score(u), outer_moved=len((u^v)&m.OUTER))
    require(results['clear_all_differences']['moved']==0,'leak')
    return dict(both_dry_differences=sorted(dry), other_differences=sorted(other),
                variations=results, cutoff=transition(order,a,b), minimal=minimal(order,a,b))


def link(routes,block,g,plan=None):
    """Analyze only the next main-line exposure. The g5 old exterior never enters."""
    require(g in (1,2,3,4),'no outgoing link')
    plan = plan or verify.spec()
    order = plan['orders'][f'{block}-{g+1}']
    rows = m.early(routes,block,g)
    for row,tag in zip(rows,('A0','B0') if g==4 else 'AB',strict=True):
        actual = routes.get((block,g+1,tag))
        if actual is not None:
            require(plate(order,m.mask(row)&m.SMALL)==m.fruit(actual),'wrong exposure')
    return ablate(order,rows)
