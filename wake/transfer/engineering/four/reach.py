"""All error-free prefixes modulo physical state and two forced off-diagonal cells."""

from collections import deque
from itertools import product
from math import lcm
from pathlib import Path

from devices import FUNCTIONS, combine
from mixed import SETUPS, MODES


def graph(p,d,w,k,wiring,mode,gate):
    period = lcm(p,d,2)
    start = (0,1,2,0,0)
    todo = deque([start])
    paths = {start:""}
    rejecting = accepting = ready = 0
    shortest = ""
    while todo:
        item = todo.popleft()
        phase,u,v,past,evidence = item
        t = phase+1
        ready += evidence==3
        for q in range(2):
            a,b = int(u>0),int(v>0)
            if not q:
                a,b = int(past%4==3),int(past.bit_count()>=k)
                if wiring=="cross":
                    a,b = b,a
            y = combine(gate,a,b)
            if y!=q:
                if evidence==3:
                    accepting += 1
                    if not shortest:
                        shortest = paths[item]+str(q)
                else:
                    rejecting += 1
                continue
            # With just one contact reported, its disagreement with y
            # forces the missing contact. Agreement can be a diagonal.
            see_a = mode=="direct" or (mode=="alternate")==bool(t%2)
            see_b = mode=="direct" or not see_a
            new = evidence
            if a!=b and ((see_a and a!=y) or (see_b and b!=y)):
                new |= 2*a+b
            successor = (t%period,min(1,u-q*a+(t%p==0)),min(2,v-q*b+(t%d==0)),
                         ((past<<1)+q)%(1<<w),new)
            if successor not in paths:
                paths[successor] = paths[item]+str(q)
                todo.append(successor)
    if len(paths)>period*6*(1<<w)*4:
        raise ValueError("state bound")
    return (len(paths),ready,rejecting,accepting,len(shortest),shortest or "-")


def records():
    data = [("p","d","w","k","wiring","condition","rule","states","ready","other_cuts",
             "identified_cuts","length","shortest")]
    for p,d,(w,k),wiring,mode,gate in product((2,3),(3,4),((5,3),(7,4)),SETUPS,MODES,FUNCTIONS):
        key = p,d,w,k,wiring,mode,gate
        data.append((*key,*graph(*key)))
    return "".join(",".join(map(str,line))+"\n" for line in data)


if __name__=="__main__":
    with Path(__file__).with_name("reach.csv").open("x",encoding="utf-8") as stream:
        stream.write(records())
