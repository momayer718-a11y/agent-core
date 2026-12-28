"""Lock each intervention before visits. The only main-line parents are A and D."""
from copy import deepcopy
from itertools import combinations
import world as m
from study import verify_row, load


def predecessor(seed, generation):
    return next(i for i, (s,g,a) in m.SLOTS.items()
                if s==seed and g==generation-1 and a in ("A","D"))


def choose(w, r):
    base = m.relation(w)
    paper_order = m.deck(r["seed"])[2]
    available = [k for k in paper_order if m.visible(w,k)]
    usable = [k for k in available if k in r["used"]]
    if not r["eligible"]:
        return "", "", "no_increment" if r["mode"] else "no_candidate"
    candidates = []
    for n in range(1,len(usable)+1):
        for comb in combinations(usable,n):
            if len(available)-n < 2:
                continue
            colors = "".join(comb)
            reduced = m.relation(m.remove(w,colors))
            cut_pair = base["paired"] and not reduced["paired"]
            if cut_pair or reduced["K"] < base["K"]:
                candidates.append(((not cut_pair,n,reduced["K"]),colors))
    if not candidates:
        return "", "", "escapes"
    d = min(candidates,key=lambda x:x[0])[1]
    mass = sum(m.visible(w,c) for c in d)
    occupied = set("".join(x for k in [*m.OUT,*m.BENCH] for x in w["places"][k]))
    pool = [k for k in available if k not in d]
    def rank(subset):
        diff = abs(sum(m.visible(w,k) for k in subset)-mass)
        clean = not (set(subset) & (set(r["used"]) | occupied))
        return (not (clean and not diff), diff)
    alternatives = list(combinations(pool,len(d)))
    if not alternatives:
        return d, "", "unmatched"
    s = "".join(min(alternatives,key=rank))
    return d, s, "targeted"


def lock(seed, generation, w, r):
    parent = predecessor(seed,generation)
    assert r["slot"]==parent
    p = dict(seed=seed, generation=generation, parent=parent, before=m.fingerprint(w),
             basis=r["mode"], step=r["contrast"], used=r["used"], relation=m.relation(w),
             without_new=r["without_new"], eligible=r["eligible"])
    if generation==5:
        starts = {a:m.final_arm(seed,w,a) for a in "FZW"}
        p.update(rule="swap_12", old=w["route"], switched=starts["W"]["route"])
    else:
        d,s,rule = choose(w,r)
        starts = dict(I=deepcopy(w), S=m.remove(w,s), D=m.remove(w,d))
        p.update(rule=rule,D=d,S=s,
                 mass={a:len(x["removed"])-len(w["removed"]) for a,x in starts.items()})
    p.update(starts={a:m.fingerprint(x) for a,x in starts.items()},
             after={a:m.relation(x) for a,x in starts.items()},
             mask_only={a:m.relation(m.reset(seed,x)) for a,x in starts.items()})
    return p, starts


def rebuild(rows, locks):
    ends, results, starts = {}, {}, {}
    indexed = {(p["seed"],p["generation"]):p for p in locks}
    assert len(indexed)==len(locks)
    for i,row in enumerate(rows,1):
        seed,g,a = m.SLOTS[i]
        if g==1:
            start=m.blank(seed)
        else:
            j=predecessor(seed,g)
            expected, fork=lock(seed,g,ends[j],results[j])
            assert indexed[seed,g]==expected
            start = fork[a]
        starts[i] = start
        ends[i],results[i] = verify_row(i,row,start)
    for (seed,g),saved in indexed.items():
        j=predecessor(seed,g)
        assert lock(seed,g,ends[j],results[j])[0]==saved
    return starts,ends,results


def next_locks(generation, rows, locks):
    _,ends,results=rebuild(rows,locks)
    assert len(rows)==3+9*(generation-2) and len(locks)==3*(generation-2)
    selections=[]
    for s in m.SEEDS:
        j=predecessor(s,generation)
        selections.append(lock(s,generation,ends[j],results[j])[0])
    return selections
