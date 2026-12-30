"""Finite cross-check using weak coordinate order and a separate sum."""

from collections import Counter
from itertools import product
from pathlib import Path

from bothgain import judge

FIELDS = ("total","worst","late")


def check(names, left, right, counts):
    old = {s:dict(zip(FIELDS,x,strict=True)) for s,x in zip(names,left,strict=True)}
    new = {s:dict(zip(FIELDS,x,strict=True)) for s,x in zip(names,right,strict=True)}
    eligible = {s for s in names if all(old[s][k]>=new[s][k] for k in FIELDS)}
    same = {s for s in eligible if old[s]["total"]==new[s]["total"]}
    winners = eligible - same
    losers = set(names)-eligible
    net = sum(x[0] for x in left)-sum(x[0] for x in right)
    answer = judge(old,dict(reversed(list(new.items()))))
    wanted = {"better":sorted(winners),"harmed":sorted(losers),"neutral":sorted(same),
              "joint":not (losers or same),"net":net}
    if answer!=wanted or type(answer["joint"]) is not bool or type(answer["net"]) is not int:
        raise ValueError(names,left,right,answer,wanted)
    counts[len(names),len(winners),len(losers),len(same),(net>0)-(net<0)] += 1


def records():
    possibilities = [(x,y,z) for x,y,z in product(range(3),repeat=3) if y<=x]
    counts = Counter()
    for a,b,c,d in product(possibilities,repeat=4):
        check(("b","A"),(a,b),(c,d),counts)
    changes = [(4+x,2+y,1+z) for x,y,z in product((-1,0,1),repeat=3)]
    for case in product(changes,repeat=3):
        check(("k","B","1"),((4,2,1),)*3,case,counts)
    for parties,expected in ((2,104976),(3,19683)):
        if sum(v for k,v in counts.items() if k[0]==parties)!=expected:
            raise ValueError("incomplete grid")
    return "parties,better,harmed,neutral,net_sign,cases\n"+"".join(
        ",".join(map(str,(*key,n)))+"\n" for key,n in sorted(counts.items()))


if __name__=="__main__":
    body = records()
    with Path(__file__).with_name("grid.csv").open("x",encoding="utf-8") as f:
        f.write(body)
    print(body,end="")
