"""Exploratory simple prior, stated before dispatching slots 16–39."""
from itertools import permutations
from world import PAPER, OUT


def first_two(w):
    pool = [c for c in PAPER if w["places"]["0"].count(c)==3]
    return [[c] for c in pool[:2]]+[[]] if len(pool)>=2 else None


def infer(w):
    # Assumed grouping by alphabet, not provided by the environment.
    consistent = []
    for p in permutations(OUT):
        if all(p[PAPER.index(c)%2] == tray for tray in OUT
               for item in w["places"][tray] for c in item if c in PAPER):
            consistent.append("".join(p))
    return consistent


def review(starts,results):
    rows=[]
    for i,r in results.items():
        w=starts[i]
        expected=first_two(w)
        chosen=r["tests"][0]["inputs"] if r["tests"] else None
        routes=infer(w)
        rows.append(dict(slot=i, predicted=expected, actual=chosen,
                         hit=expected is not None and expected==chosen, possible=routes,
                         unique=len(routes)==1, correct=routes==[w["route"]]))
    return rows
