"""Build a complete ledger. Each route starts from a fresh copy of the warm history."""

from functools import lru_cache
from itertools import permutations,product
from pathlib import Path

from tracks import DELAY, ELAPSED, begins, commands, course, cyclic, drive, given, phase_test

ROOT = Path(__file__).resolve().parent
PRIORITIES = tuple("".join(p) for p in permutations("ABC"))
ROUTES = ("AB","AC","ABC")
HEADER = ("a,b,c,order,base,local,departed,fixed,reset,donor,toggle,"
          "first_wait,first_effect,reset_fork,donor_fork,phases,cycle")


def words(size):
    if size not in (3,4):
        raise ValueError(size)
    return tuple(format(i,"0"+str(size)+"b") for i in range(1<<size)
                 if size==3 or i not in (0,5,10,15))


def rank(names,order):
    visible = [x for x in order if x in names]
    return tuple(visible.index(x) for x in names)


def warm(factory, a, b, front, cost):
    ab = factory(),factory()
    site = course((a,b),rank("AB",front),cost)
    history = drive(ab,site,0,12)
    if any(DELAY[x[0]] for x in history):
        raise ValueError("first action changed")
    return ab,history


warm = lru_cache(maxsize=2048)(warm)


def solo(factory,c):
    person = factory()
    receipt = drive((person,),course((c,),(0,),0),0,12)
    if receipt!=("1"*12,):
        raise ValueError("unexpected isolated history")
    return person


solo = lru_cache(maxsize=32)(solo)


def complement(word):
    return word.translate(str.maketrans("01","10"))


def after(factory,triplet,order,cost,route,cycles):
    a,b,c = triplet
    front = "AB" if order.index("A")<order.index("B") else "BA"
    old,_ = warm(factory,a,b,front,cost)
    replacement = warm(factory,a,complement(b),front,cost)[0][0]
    saved = dict(zip("ABC",(*old,solo(factory,c)),strict=True))
    pattern = dict(zip("ABC",triplet,strict=True))
    actors = tuple(saved[key] for key in route)
    track = course(tuple(pattern[key] for key in route),rank(route,order),cost)
    normal = drive(tuple(p.copy() for p in actors),track,12,12)
    reset = drive(tuple(p.copy(erase=True) for p in actors),track,12,12)
    donor = drive(tuple(p.copy() for p in (replacement,*actors[1:])),track,12,12)
    blind = tuple(tuple(factory().choose(16*(12+i)+int(w[i%len(w)])) for i in range(12))
                  for w in (pattern[s] for s in route))
    if any(any(row) for row in blind):
        raise ValueError("erasure differs from immediate")
    base = given(track,blind)
    fixed = given(track,((1,)*12,)*len(route))
    if len(route)==2:
        name = next(s for s in "ABC" if s not in route)
        departed = drive((saved[name].copy(),),course((pattern[name],),(0,),0),12,12)[0]
        key = (track[0][0],tuple(pattern[x] for x in route),rank(route,order),cost,
               tuple(p.signature(192) for p in actors))
        if key not in cycles:
            cycles[key] = cyclic(actors,track)
        cycle = cycles[key]
    else:
        departed = cycle = "-"
    if route=="AC":
        toggle = drive(tuple(p.copy() for p in actors),track,12,12,1-DELAY[normal[0][0]])
    else:
        toggle = ("-",)
    return (a,b,c,order,"".join(base),"".join(normal),departed,"".join(fixed),
            "".join(reset),"".join(donor),"".join(toggle),begins(normal,base,DELAY),
            begins(normal,base,ELAPSED),begins(normal,reset,DELAY),begins(normal,donor,DELAY),
            phase_test(normal,base,track,cost),cycle)


def records(factory,tag,size):
    group = words(size)
    raw = {}
    cycles = {}
    for cost in (0,2):
        training = ["a,b,front,warm"]
        for a,b in product(group,repeat=2):
            for front in ("AB","BA"):
                _,receipt = warm(factory,a,b,front,cost)
                training.append(",".join((a,b,front,"".join(receipt))))
        raw[f"{tag}_warm_{cost}.csv"] = "\n".join(training)+"\n"
        for route in ROUTES:
            lines = [HEADER]
            for triple in product(group,repeat=3):
                for order in PRIORITIES:
                    row = after(factory,triple,order,cost,route,cycles)
                    lines.append(",".join(map(str,row)))
            raw[f"{tag}_{route}_{cost}.csv"] = "\n".join(lines)+"\n"
    return raw


def save(raw):
    for name,body in raw.items():
        size = len(body.encode("utf-8"))
        if size>=4000000:
            raise ValueError("oversize ledger",name,size)
        with (ROOT/name).open("x",encoding="utf-8") as f:
            f.write(body)
        print(name,body.count("\n")-1,size,flush=True)


if __name__=="__main__":
    from meter import Meter
    save(records(Meter,"one_dev",3))
