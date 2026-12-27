"""Optional slow check. Rename all ten objects in one fixed, four-pair panel.

No imports from the implementation of the habits or the trial machinery.
Pairing in the original space is 01 23 45 67, with 8 and 9 unmatched.
"""
from collections import Counter
from itertools import permutations
from math import factorial


def exhaustive():
    bins=[Counter(),Counter(),Counter()]
    for rank in permutations(range(10)):
        # rank maps a displayed position to an old object. Read the first
        # occurrence of each underlying pair in the new alphabet.
        arms=[]
        free=0
        for i in rank:
            if i in (8,9):
                if not free:
                    free=1<<i
            elif (i^1) not in arms:
                arms.append(i)
        first,second,third,_=arms
        core=(3<<(first&~1)) | (3<<(second&~1))
        unused=next(i for i in rank if not (1<<i)&core)
        for hits,fill in zip(bins,(free,1<<third,1<<unused),strict=True):
            mask=core|fill
            hits[min(mask,1023^mask)]+=1
    return bins


def summary():
    perfect,split,mixed=exhaustive()
    if any(sum(v.values())!=factorial(10) for v in (perfect,split,mixed)):
        raise ValueError('missing permutations')
    if set(perfect)&set(split) or set(mixed)!=set(perfect)|set(split):
        raise ValueError('outcomes misclassified')
    def kept(m):
        return sum((m>>i)&3 in (0,3) for i in (0,2,4,6))
    if any(kept(m)!=4 for m in perfect) or any(kept(m)!=3 for m in split):
        raise ValueError('wrong score')
    observed=[(len(v),dict(Counter(v.values()))) for v in (perfect,split,mixed)]
    if observed!=[(6,{604800:6}),(24,{151200:24}),(30,{362880:6,60480:24})]:
        raise ValueError(observed)
    return observed


if __name__=='__main__':
    print(factorial(10),summary())
