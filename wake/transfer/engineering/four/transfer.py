"""Twelve-step transfer conditions. Only the host knows the reporting schedule."""

from devices import NEXT, encode
from dispatch import run, save

CONDITIONS = ("direct","late","missing","alternate","reverse","noise","sync","shadow")


def measured(event, t, swap, mode):
    # Each returned pair is (value, first available tick). None means never.
    q, a, b, y = event
    if swap:
        a,b = b,a
    ta = tb = ty = t
    if mode=="late":
        ta = t+2*(t%2)
        tb = t+2*(1-t%2)
        ty = t+1
    elif mode=="missing":
        tb = None
    elif mode in ("alternate","reverse"):
        if (t%2==1) == (mode=="alternate"):
            tb = None
        else:
            ta = None
    elif mode=="noise" and t%3==0:
        a = 1
    left,right = (a,ta),(b,tb)
    if swap:
        left,right = right,left
    return q,(left,right,(y,ty))


def view(events,before,swap,mode):
    chars = []
    for t,event in enumerate(events,1):
        q, cells = measured(event,t,swap,mode)
        vals = [x if seen is not None and seen<before else 2 for x,seen in cells]
        chars.append(encode(q,*vals))
    return "".join(chars)


def records():
    return run(12,NEXT,CONDITIONS,view)


if __name__=="__main__":
    save(records())
