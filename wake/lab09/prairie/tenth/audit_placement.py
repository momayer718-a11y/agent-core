"""Closed-form counts for a period and an independent all-pair and witness check."""
import csv
from pathlib import Path
from audit_grid import check,witness


def audit():
    with Path(__file__).with_name('placement.csv').open() as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        r,M = int(row['r']),int(row['n'])+1
        D,t = 4*r,M//2
        p = D*r
        base = [False]*D+[True]*D
        case = row['case']
        if case=='block':
            base = base[D//2:]+base[:D//2]
        elif case=='mix':
            base = [False,True]*(D//2)+[True,False]*(D//2)
        seq = [t+1 if flag else p for flag in base],[t+D if flag else M-p-D for flag in base]
        check(M,seq,row)
        T = int(row['required'])
        assert int(row['last'])==T-1
        if case=='mix' and r>=8:
            assert 4*(t-3*p-2*D)-1<=T<=4*(t+p)+3
            assert T==4*(t-2*p)-2*D+2
            witness(M,seq,t+1+2*p,t+2*p+D,T-1,True)
        if case!='mix':
            assert T<=22*D
    assert len(rows)==12
    print('Initialization trials, all pairs:',len(rows))


if __name__=='__main__':
    audit()
