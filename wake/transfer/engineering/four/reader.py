"""No device import. Receive old observations, then only as-of prefixes."""

import json
import sys

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqr"
DECODE = {ch:(i//27, (i//9)%3, (i//3)%3, i%3) for i,ch in enumerate(ALPHABET)}
TABLES = tuple(format(i,"04b") for i in range(16))


def mask_for(a, b, y):
    cells = [2*u+v for u in (0,1) for v in (0,1) if a in (2,u) and b in (2,v)]
    return sum(1<<i for i,f in enumerate(TABLES) if y==2 or any(int(f[j])==y for j in cells))


COMPATIBLE = {ch:mask_for(a,b,y) for ch,(_,a,b,y) in DECODE.items()}


def choices(mask):
    return "".join(format(i,"x") for i in range(16) if mask & (1<<i)) or "-"


def fixed(bits):
    return ("3"*int(bool(bits&1)) + "5"*int(bool(bits&2))) or "-"


def compare(left, right):
    return "3" if left>right else "5" if right>left else "35"


def train(old):
    answers = [set(),set()]
    possible = 65535
    for ch in old:
        q,a,b,y = DECODE[ch]
        if 2 in (a,b,y):
            raise ValueError("incomplete original observation")
        answers[q].add(y)
        possible &= COMPATIBLE[ch]
    if any(len(row)!=1 for row in answers):
        raise ValueError("old predictor is unresolved")
    return tuple(next(iter(row)) for row in answers), possible


def advise(log, old, initial):
    full = part = initial
    high = low = 3
    last = [0,0]
    count = [0,0]
    risk = 0
    for t,ch in enumerate(log,1):
        q,a,b,y = DECODE[ch]
        part &= COMPATIBLE[ch]
        if 2 not in (a,b,y):
            full &= COMPATIBLE[ch]
            if y==1:
                high &= a+2*b
            else:
                low &= 3-a-2*b
        for i,x in enumerate((a,b)):
            if x != 2 and x != old[q]:
                risk |= 1<<q
            if x==1:
                last[i] = t
                count[i] += 1
    return [risk,choices(full),choices(part),fixed(high),fixed(low),fixed(high & low),
            compare(*last),compare(*count)]


if __name__ == "__main__":
    model = train(json.loads(sys.stdin.readline()))
    print(json.dumps(model), flush=True)
    for packet in sys.stdin:
        # No cross-question statistics or identifiers enter an individual decision.
        print(json.dumps([advise(log,*model) for log in json.loads(packet)],separators=(",",":")),flush=True)
