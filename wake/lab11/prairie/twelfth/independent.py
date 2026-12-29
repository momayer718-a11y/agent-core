"""A second calculation from visit positions, with no event simulator imports."""
import csv
import json
from collections import Counter
from itertools import product, combinations, permutations
from math import comb, factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDERS = ["".join(p) for p in permutations("0123")]
PLUG = (4,2,7,0,5,3,1,6)
LIVE = tuple(1<<PLUG.index(i) for i in range(4))
QUIET = (-1,-1)
MODES = ("both","still","outer","inner","bypass")
SAME = "XYYX"


def read(name):
    return [json.loads(line) for line in (HERE/name).read_text().splitlines()]


def signature(a,b,mode):
    # Invert each track. We need only the two visits of each source.
    server = [(i,4+a.index(str(i))) for i in range(4)]
    outside = [(i,4+b.index(str(i))) for i in range(4)]
    if mode in ("outer","still"):
        server = [QUIET]*4
    if mode in ("inner","still"):
        outside = [QUIET]*4
    taps = [QUIET]*4 if mode=="bypass" else server
    return taps,[(server+outside)[i] for i in PLUG]


def maps(mask):
    return {"X":(int(bool(mask&1)),int(not(mask&2)),2),
            "Y":(0,1+int(bool(mask&4)),2-int(bool(mask&8)))}


def hit(m,v,word):
    for letter in word:
        v = m[letter][v]
    return v


def word(rx,ry):
    if rx==ry:
        return SAME
    return "YXYX" if rx else "XYXY"


def contact(m,x,y):
    v = 1
    first = hit(m,v,SAME)
    for _ in range(14):
        v = hit(m,v,SAME)
    values = [v]
    unresolved = [True]
    for t in range(8):
        v = hit(m,v,word(t in x,t in y))
        values.append(v)
        unresolved.append(unresolved[-1] and ((t in x)==(t in y)))
    # All reachable resting positions on these boards are fixed.
    assert hit(m,v,SAME)==v
    values.append(v)
    unresolved.append(unresolved[-1])
    assert (first==1)==(values[0]==1)
    return tuple(v==1 for v in values), tuple(unresolved)


def codes(row):
    missed = sum(1 for v,w in zip(row,LIVE) if not v&w)
    off = sum((m&sum(LIVE)).bit_count() for m in row)-4+missed
    false = sum((m & ~sum(LIVE)).bit_count() for m in row)
    correct = sum(v==w for v,w in zip(row,LIVE))
    return missed,off,false,correct


def show(row):
    return ".".join("%02x"%i for i in row)


def grid(mask,mode,archive,base,wire_rows):
    m = maps(mask)
    lookup = {}
    n,hist,earliest = Counter(),Counter(),Counter()
    examples,all_examples = {},{}
    panel = [Counter() for k in range(10)]
    counts = [Counter() for k in range(10)]
    silent = mode in ("outer","still")
    for a,b in product(ORDERS,repeat=2):
        x,y = signature(a,b,mode)
        rows = [[0]*4 for k in range(10)]
        consistent = True
        for i,xa in enumerate(x):
            for j,yb in enumerate(y):
                pair = (xa,yb)
                if pair not in lookup:
                    lookup[pair] = contact(m,xa,yb)
                gates,uncertain = lookup[pair]
                if gates != uncertain:
                    consistent = False
                for k,connected in enumerate(gates):
                    if connected:
                        rows[k][i] += 1<<j
        rows = list(map(tuple,rows))
        first = rows.index(LIVE) if LIVE in rows else -1
        earliest[str(first)] += 1
        for t,row in enumerate(rows):
            d,o,e,r = codes(row)
            code = f"{d},{o},{e},{r}"
            panel[t][code] += 1
            all_examples.setdefault(code,[a+"-"+b,t,show(row)])
            counts[t].update(missed=d,foreign_row=o,outsider=e,rows=r,exact=int(r==4))
        n.update(boards=1,constant=1,affected_rows=0 if silent else 4,
                 all_signs=int(consistent),next_exact=int(r==4),forever=int(r==4),
                 exact_rows_forever=r,pre_full=int(rows[0]==(255,)*4))
        hist[code] += 1
        examples.setdefault(code,[a,b,show(rows[-1])])
        if mask==7:
            observed = (0,)*4 if silent else LIVE
            row = wire_rows.pop((mode,a,b))
            assert row == [mode,a,b,show(LIVE),show(observed),*map(show,rows),
                           str(first),"0","15",code], (mode,a,b)
    if archive is not None:
        expected = dict(mask=mask,mode=mode,quiet=hit(m,1,SAME)==1,n=n,
                        first=earliest,step=counts,next=hist,periods={"0/15":576},
                        example=examples)
        assert expected == archive, (mask,mode)
    if base is not None:
        after = dict(constant=576)
        if mode in ("both","still"):
            after["full_next"] = 576
        assert all(k=="-1" for k in earliest)
        assert base == dict(after=after,mode=mode,example=all_examples,first=earliest,
                            observed={str(0 if silent else 4):576},periods={"0/15":576},
                            steps=panel,symmetry=13*576 if mode=="both" else 0)


def passes(k,l):
    # Count relative permutations fixing exactly l of the k former ties.
    return 24*comb(k,l)*sum((-1)**r * comb(k-l,r)*factorial(4-l-r)
                             for r in range(k-l+1))


def classify(a,b):
    return ("T" if a else "F")+("T" if b else "F")


def swap_columns(r,i,j):
    t = (1<<i) | (1<<j)
    return [v^t if (v&t).bit_count()==1 else v for v in r]


def use(road,peer):
    x,y = signature(road,peer,"both")
    sets = [{j for j in range(8) if x[i]==y[j]} for i in range(4)]
    masks = [sum(1<<j for j in candidates) for candidates in sets]
    k = sum(len(s)-1 for s in sets)
    assert k == sum(u==v for u,v in zip(road,peer))
    # Each of k ambiguous pairs may have either assignment of origins.
    possibilities = list(product(*sets))
    assert len(possibilities)==2**k
    external = {y[PLUG.index(t)] for t in range(4,8)}
    for choice in possibilities:
        assert len(set(choice))==4
        assert all(x[i]==y[j] for i,j in enumerate(choice))
        assert {y[j] for j in range(8) if j not in choice}==external
    assert [{pick[i] for pick in possibilities} for i in range(4)] == sets
    result = dict(roads=road+"-"+peer,loads=[1,16,256//(2**k)],
                  remap=dict(boards=23,exact=0,missed=72,foreign=72,outside=k*23,rows=(4-k)*5),
                  replay=dict(same=4,retained=4,exact=0),same_again=1)
    delays = Counter()
    for j in range(8):
        real = PLUG[j]<4
        kind = "live" if real else "outer"
        # A matched column becomes mismatched. Two distinct visit sets
        # of equal size cannot be made equal by changing just one slot.
        affected = any(j in s for s in sets)
        lost = real
        after = not real and k==int(affected)
        delays[kind+"_"+classify(k==0,after)] += 8
        delays[kind+"_lost"] += int(lost)*8
        delays[kind+"_same"] += int(not affected)*8
    delays["live_repaired"] = 0
    result["delay"] = dict(delays)
    result["repeat"] = {str(k)+"/"+str(l):passes(k,l) for l in range(k+1) if passes(k,l)}
    change = Counter()
    for i,j in combinations(range(8),2):
        ref = swap_columns(LIVE,i,j)
        fresh = swap_columns(masks,i,j)
        retained = [p&q for p,q in zip(masks,fresh)]
        distinct = sum(s!=t for s,t in zip(LIVE,ref))
        diff = sum((v^t).bit_count() for v,t in zip(retained,ref))
        missing = sum(not(v&t) for v,t in zip(retained,ref))
        prefix = str(distinct)+"_"
        change[prefix+classify(fresh==ref,retained==ref)] += 1
        change[prefix+("tie" if diff==k else "worse" if diff>k else "better")] += 1
        change[prefix+"lost"] += missing
    result["swaps"] = dict(change)
    return result


def main():
    drops = [k for k in range(37) if k%3==2 and k%5==4]
    assert drops == [14,29]
    initial = read("baseline.jsonl")
    shapes = read("faces.jsonl")
    assert len(initial)==5 and len(shapes)==21 and shapes[16]==dict(selected=7)
    with (HERE/"wiring.tsv").open() as f:
        lines = list(csv.reader(f,delimiter="\t"))[1:]
    wires = {tuple(row[:3]):row for row in lines}
    assert len(lines)==len(wires)==2880
    for mode,stored in zip(MODES,initial):
        grid(15,mode,None,stored,wires)
    for m in range(16):
        grid(m,"both",shapes[m],None,wires)
    for i,mode in enumerate(MODES[1:]):
        grid(7,mode,shapes[17+i],None,wires)
    assert not wires
    print("Matched five baseline modes, 16 geometries and 2880 wiring histories.")
    # Validate the defective pulse with a different unit of time.
    for d in (0,6):
        delayed = [(2+d,"X"),(14+d,"X"),(6+5+d,"Y"),(10+5+d,"Y")]
        letters = "".join(ch for _,ch in sorted(delayed))
        assert hit(maps(7),1,letters)==2
    tests = read("challenges.jsonl")
    assert len(tests)==577
    duplicates = Counter()
    for (a,b),actual in zip(product(ORDERS,repeat=2),tests[:-1],strict=True):
        predicted = use(a,b)
        assert actual == predicted, (a,b,predicted,actual)
        duplicates[sum(i==j for i,j in zip(a,b))] += 1
    total = tests[-1]
    assert total["boards"] == total["same_again"] == 576
    for field in ("remap","replay","delay","repeat","swaps"):
        counts = Counter()
        for record in tests[:-1]:
            counts.update(record[field])
        assert counts == total[field]
    assert [sum(row["loads"][k] for row in tests[:-1]) for k in range(3)] == total["loads"]
    assert duplicates == {0:216,1:192,2:144,4:24}
    print("Ambiguous pairs per layout",sorted(duplicates.items()))
    assert sum(passes(k,0)*n for k,n in duplicates.items())==260928
    assert sum(256*n//(2**k) for k,n in duplicates.items())==89472
    print("All payload, timing, playback, remapping and two-release cases matched.")
    print("One-release exact 216 of 576. Two-release exact 260928 of 331776.")


if __name__ == "__main__":
    main()
