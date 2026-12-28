"""Program copies. These are not visitor outcomes."""
from itertools import permutations
from copy import deepcopy
from world import check, reset, SEEDS, OUT, CAP, blank, goals, run, relation, visible, where, surface, remove
from verify import independent, make, measure


def execute(start, ops):
    history, errors, sealed = run(start, ops)
    w, bad, closed = independent(start, ops)
    assert not errors and not bad and closed and sealed
    assert w == history[-1] and measure(w) == relation(w)
    return w


def test():
    routes = trials = masks = 0
    for seed in SEEDS:
        assert make(seed)==blank(seed)
        for perm in permutations(OUT):
            z = blank(seed)
            z["route"] = "".join(perm)
            routes += 1
            # Unknown mapping, no target reached yet. Two physical tests can determine the third.
            for gen in range(1,6):
                a,b = goals(seed, gen)
                queries = {**a, **b}
                base = [["open"]]
                end = [["put", x, "0", str(1+perm.index(dest))] for x,dest in queries.items()]
                end += [["go"], ["end"]]
                for prefix in ([], [["put","p","0","1"],["put","q","0","2"],["go"],["look"]],
                               [["put","p","0","1"],["go"],["look"],["put","p","0","2"],["go"],["look"]]):
                    ops = base+prefix+end
                    assert len(ops)<=CAP
                    result = execute(z, ops)
                    assert all(where(result,k)==v for k,v in queries.items())
                    if prefix:
                        observed = [surface(t) for cmd,t in zip(ops,run(z,ops)[0][1:]) if cmd==["look"]]
                        first = next(k for k in OUT if "p" in observed[0][k])
                        second = next(k for k in OUT if k!=first and observed[-1][k])
                        assert (first, second)==perm[:2]
                    trials += 1
            for n in (1,4,8):
                reduced = remove(z,"rstuvwxy"[:n])
                clear=reset(seed,reduced)
                check(clear)
                assert clear["removed"]==reduced["removed"] and surface(clear)==surface(reduced)
                assert relation(reduced)["K"]==1
                assert surface(reduced)==surface(remove(blank(seed),"rstuvwxy"[:n]))
                masks += 1
            # Same visible piles after one piece leaves, opposite need for another.
            x = next(iter(goals(seed,1)[0]))
            sent = execute(z,[["put",x,"0","1"],["go"],["end"]])
            lost = execute(z,[["put",x,"0","bin"],["end"]])
            wrong = execute(z,[["put",x,"0","2"],["go"],["end"]])
            assert surface(sent)==surface(lost)==surface(wrong)
            assert where(sent,x)==perm[0] and where(lost,x)=="" and where(wrong,x)==perm[1]
            # Same route observations for a spectator, different source choices.
            loaded = [["put","p","0",str(1+perm.index("A"))],["put","q","0",str(1+perm.index("B"))]]
            witness = execute(z,loaded+[["go"],["end"]])
            assert relation(witness)["K"]==6
            assert surface(witness)["A"]==["p"] and surface(witness)["B"]==["q"]
    return dict(routes=routes, attainable=trials, mask_checks=masks,
                ambiguous_histories=routes, identical_paper_views=routes)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print(test())
