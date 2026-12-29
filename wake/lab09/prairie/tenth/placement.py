"""Intervene on the bottom layer only. Keep every wire in place."""
from collections import Counter
import csv
import sys

from grid import Tree, Design, common
from audit_grid import scan


def change(seq,case):
    tree = Tree(seq)
    D = len(seq)//2
    before = list(tree.leaves)
    for slot in range(D):
        at = 1
        v = slot
        while at<D:
            at = 2*at+(v%2)
            v //= 2
        tree.flags[at] = int((case=='block' and slot>=D//2) or
                             (case=='mix' and slot%2==1))
    flips = sum(tree.flags)
    assert flips==(0 if case=='zero' else D//2)
    after = tree.cycle()
    assert tree.leaves==before and Counter(after)==Counter(seq)
    return flips,after


def supplemental(M,seq,observed,cap):
    # Only after primary censoring. No extrapolation beyond the registered time cap.
    if scan(M,seq,cap) is not None:
        return ['unresolved',cap,*scan(M,seq,cap)]
    a,b = observed,cap
    while a+1<b:
        mid = (a+b)//2
        if scan(M,seq,mid) is None:
            b = mid
        else:
            a = mid
    return ['exact',a,*scan(M,seq,a)]


def tables():
    output = [['r','n','vote_pairs','case','flips','cap','status','prefixes',
               'common_length','line','short','basis','resolved','last','vote_a','vote_b',
               'required','under_22D']]
    for r in (4,8,16,32):
        M = 4*r**3
        g = Design(r,M)
        p = g.h*r
        K = M//2+p
        cap = 4*K+3
        for case in ('zero','block','mix'):
            moved = [change(seq,case) for seq in g.hardware()]
            seq = [a for _,a in moved]
            primary = common(M-1,seq,cap)
            if primary[0]=='exact':
                result = ['tree','exact',*primary[2:]]
            else:
                result = ['triangle',*supplemental(M,seq,primary[2],cap)]
            T = result[2]+1 if result[1]=='exact' else ''
            output.append([r,M-1,M*(M-1),case,sum(f for f,_ in moved),cap,*primary,*result,
                           T,T<=22*g.D if T else ''])
    return [output]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[0])
