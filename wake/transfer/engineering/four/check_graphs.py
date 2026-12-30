"""Second finite-state construction. Filter whole response tables directly."""

import csv
from itertools import product
from math import lcm
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TABLES = ("0011","0101","0001","0111")
LABELS = ("A","B","and","or")


def observe(kind, t, x, y, out):
    # Enumerate every value for an unrecorded lane, including the diagonal.
    xs = (x,)
    ys = (y,)
    if kind!="direct":
        if t%2==int(kind=="alternate"):
            ys = (0,1)
        else:
            xs = (0,1)
    return frozenset(row for row in TABLES if any(row[u*2+v]==out for u in xs for v in ys))


def check_graph(p,d,w,k,layout,kind,gate):
    # Maintain *spent* tokens, three independent phases, a request tuple,
    # and the set of histories' surviving tables. Expand distance layers.
    marks = {(i,x,y,z):observe(kind,i,x,y,z) for i,x,y in product(range(2),repeat=3)
             for z in "01"}
    start = (0,0,0,0,0,(0,)*w,frozenset(TABLES))
    frontier = {start:""}
    seen = {start}
    capable = early = rest = 0
    response = TABLES[LABELS.index(gate)]
    best = None
    while frontier:
        fresh = {}
        for state,prefix in frontier.items():
            r,s,z,used,debt,recent,allowed = state
            if response not in allowed:
                raise ValueError("true table eliminated")
            solved = len(allowed)==1
            capable += solved
            idle = (int(sum(recent[-2:])==2),int(sum(recent)>=k))
            if layout=="cross":
                idle = tuple(reversed(idle))
            for bit,(a,b) in enumerate((idle,(int(used==0),int(debt<2)))):
                y = response[a*2+b]
                proposal = prefix+str(bit)
                if int(y)!=bit:
                    if solved:
                        early += 1
                        if best is None or (len(proposal),proposal)<(len(best),best):
                            best = proposal
                    else:
                        rest += 1
                    continue
                nx,ny = (r+1)%p,(s+1)%d
                xcost = min(used+bit,1)
                ycost = min(debt+bit,2)
                successor = (nx,ny,1-z,max(xcost-int(nx==0),0),max(ycost-int(ny==0),0),
                             (*recent[1:],bit),allowed & marks[(1-z,a,b,y)])
                if successor not in seen and (successor not in fresh or proposal<fresh[successor]):
                    fresh[successor] = proposal
        seen.update(fresh)
        frontier = fresh
    if len(seen)>lcm(2,p,d)*6*(2**w)*4:
        raise ValueError("unreachable excess")
    return (len(seen),capable,rest,early,len(best or ""),best or "-")


def records():
    source = (ROOT/"reach.csv").read_text(encoding="utf-8").splitlines()
    rows = list(csv.reader(source))[1:]
    registry = {}
    for line in rows:
        p,d,w,k = map(int,line[:4])
        tag = p,d,w,k,*line[4:7]
        if tag in registry:
            raise ValueError("duplicate graph",tag)
        registry[tag] = tuple(line[7:])
    if len(registry)!=192:
        raise ValueError("missing graph")
    count = 0
    for p,d,(w,k),layout,mode,gate in product((2,3),(3,4),((5,3),(7,4)),
                                             ("mixed","cross"),("direct","alternate","reverse"),LABELS):
        tag = p,d,w,k,layout,mode,gate
        expected = check_graph(*tag)
        if tuple(map(str,expected))!=registry[tag]:
            raise ValueError(tag,expected,registry[tag])
        count += expected[0]
    return len(rows), count


if __name__=="__main__":
    print("Independent graphs and states",*records())
