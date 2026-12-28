"""Post-hoc conditional prices after one initial paid quote. This is a program test."""
from functools import cache
from blocks import ZERO, need, relation, change, quotes


def after_quote(h):
    @cache
    def best(p,left,cars):
        if cars==0:
            return (0,999) if relation(p) else (999,0)
        # A subsequent query consumes another slot while leaving all prices unchanged.
        # Thus it cannot reduce either lower bound for a planner who knows the prices.
        ship=min(quotes(p,h))
        values=[ship+x for x in best(p,left,cars-1)]
        if left:
            for axis in range(4):
                for sign in (1,-1):
                    q=change(p,axis,sign)
                    if q is not None:
                        alt=best(q,left-1,cars)
                        values=[min(v,1+x) for v,x in zip(values,alt)]
        return tuple(values)
    before=best(ZERO,8,3)
    after=[1+value for value in best(ZERO,7,3)]
    need(max(after)<999,"unreachable branch")
    return dict(before=list(before),after=after)


def conditional(opt):
    out={}
    for h in range(4,7):
        values=after_quote(h)
        need(values["before"]==[opt[str(h)][s]["best"] for s in ("R","not_R")],"baseline comparison")
        out[str(h)]=values
    return out


if __name__=="__main__":
    from observe import read
    print(conditional(read("optimum.json")))
