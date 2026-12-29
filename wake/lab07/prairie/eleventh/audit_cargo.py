"""Independently enumerate all five-edge base combinations, films and cuts."""
from collections import Counter
from itertools import chain, permutations, product
from audit import (SOURCES, BATH, System, compact, same, data, draw, index,
                   result, wet)

GRID = 'n t source C'


def class_of(p):
    ok = 'A' if p.wet=='all' else 'S' if p.wet=='part' else 'Z'
    if p.times:
        ok = 'Y' if p.wet=='all' else 'p'
        if p.bad:
            return 'b' if p.wet=='all' else 'c'
    return ok if p.steady else ok.lower()


def codes(b,t,m,u,n,exams,counts,check):
    path = b.path[m]
    for source,c in SOURCES:
        ink = BATH[source,c]
        v = b.simulate(u.all[0],ink,d=t)
        assert v.all[:2]==u.all[:2] and v.word[0]==u.word[0]==m
        r = result(v,m,path)
        label = class_of(r)
        if label=='Y':
            key = str(n),str(t),source,str(c)
            drained = {k:tuple(z if i not in path else 0 for i,z in enumerate(rate)) for k,rate in ink.items()}
            info = []
            for s in v.cyc:
                a = b.simulate(s,d=t)
                o = b.simulate(s,ink,t,exclude=m)
                d = b.simulate(s,drained,t)
                info.append(int(not any(min(x[i] for i in path) for x in a.cyc))+
                            2*int(not all(map(draw,o.cyc)))+
                            4*int(not any(min(x[i] for i in path) for x in d.cyc)))
            same(exams.pop(key),'start period uses bits',v.at,r.size,r.times,compact(info))
            if min(info)==7:
                label = 'D'
                if check:
                    check(key,b,t,m,u,v,ink)
            elif max(info)==7:
                label = 'J'
        counts[label] += 1
        yield label


def inspect(check=None):
    grp = chain(data('grid1'),data('grid2'))
    targets = index('focus1','n t')
    exams = index('exam1',GRID)
    denominators,six = Counter(),Counter()
    serial = 0
    orders = [''.join(seq) for seq in permutations('abcde') if seq[0]<seq[-1]]
    for H in range(2,7):
        capacity = 3*H
        for q,order,slow,road,k in product(range(3,8),orders,range(11),'LR',range(1,H)):
            serial += 1
            wear = [3]*5
            if slow:
                wear[(slow-1)//2] = 1+(slow-1)%2
            b = System(H,q,order,wear,dict(L=0,R=1,I=5))
            path = b.path[road]
            start = list(wear)
            for i in path:
                start[i] = capacity-(k-1)*wear[i]
            start[4] = capacity
            broken = b.tomorrow(tuple(start),'-')
            assert draw(start) and not draw(broken)
            reach = draw(b.tomorrow(broken,road))
            letters = []
            for t in range(capacity+1):
                m = b.pick(broken,t)
                if m=='I':
                    letters.append('I')
                elif not reach:
                    letters.append('N')
                elif any(map(draw,b.simulate(broken,d=t,exclude=road).all)):
                    letters.append('B')
                else:
                    assert m==road
                    u = b.simulate(broken,d=t)
                    if m in u.tail:
                        letters.append('F')
                    elif m in u.word[1:]:
                        letters.append('T')
                    elif any(all(h[j] for j in path) for h in u.cyc):
                        letters.append('W')
                    else:
                        bad = sum(not draw(h) for h in u.cyc)
                        letters.append('x' if bad else 'X')
                        target = targets.pop((str(serial),str(t)))
                        cases = list(codes(b,t,m,u,serial,exams,six,check))
                        same(target,'start gaps period L4 L6 L8 R4 R6 R8',u.at,bad,len(u.cyc),*cases)
            same(next(grp),'n H q chain wear m k tests',serial,H,q,order,compact(wear),road,k,''.join(letters))
            denominators.update(letters)
    assert not targets and not exams and next(grp,None) is None
    assert denominators==dict(I=502200,N=542696,B=281380,F=68612,T=15494,W=71634,X=64,x=2920)
    assert six==dict(z=13950,Z=1464,Y=1142,A=586,S=298,D=236,b=208,p=16,J=4)
    print('Independent five-edge reconstruction passed,',denominators.total(),'base combinations,',
          six.total(),'flow pairs and',six['D'],'all-phase matches.',flush=True)
