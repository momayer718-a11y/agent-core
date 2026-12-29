"""Factorial exchange at the previously selected old board and single-deposit omissions."""
from itertools import product
import sys
from world import emit,read
from audit import classify, rebuild, walk, when

CROSS='partner bits count omit q0 q1 q2 q3 q4 q5 code dry wet stable prefix period'
SINGLE='stamp car edge paired first_change difference omit code dry wet stable prefix period'


def assess(s, f, t, who, life, omit):
    writes=f(s)[1]
    assert writes[who]==t and writes[1-who]!=t
    front,ring=walk(f(s,omit=who if omit else -1)[0],f)
    code=classify(ring,f,t,life)
    dry,wet,stable=when(front,ring,t,life)
    return code,dry,wet,stable if code=='R' else -1,len(front),len(ring)


def run():
    row=next(v for v in read('route.csv') if v['life']=='24' and v['seed']=='937305'
             and v['target']=='5' and v['draw']=='1' and v['phase']=='7')
    u,f,base,ring,a,b=rebuild(row)
    day=420
    x=base[u['phase']]
    y=ring[(day-u['entry'])%len(ring)]
    t=u['target']
    life=u['life']
    who=u['owner']
    assert who==0 and x[0]==y[0] and x[2]==y[2] and x[3][t]==y[3][t]
    diff=[i for i in range(6) if x[3][i]!=y[3][i]]
    assert diff==[2,3,4]
    arms,firsts=[],[]
    for partner in (0,1):
        for bits in product((0,1),repeat=len(diff)):
            q=list(x[3])
            for bit,k in zip(bits,diff):
                q[k]=(x,y)[bit][3][k]
            m=(x[0],(x,y)[partner][1],x[2],tuple(q))
            for omit in (0,1):
                arms.append((partner,''.join(map(str,bits)),sum(bits)+partner,omit,
                             *(life-v for v in q),*assess(m,f,t,who,life,omit)))
    def actual(when):
        return ring[(when-u['entry'])%len(ring)]
    assert day-life>=u['entry']
    for stamp in range(day-life,day):
        for other,edge in enumerate(f(actual(stamp))[1]):
            if edge<0 or edge==t:
                continue
            s=f(actual(stamp),omit=other)[0]
            change=-1
            for moment in range(stamp+1,day+1):
                ref=actual(moment)
                if (s[:3],s[3][t])!=(ref[:3],ref[3][t]) and change<0:
                    change=moment
                if moment<day:
                    s=f(s)[0]
            same=change<0 and f(s)[1][who]==t and f(s)[1][1-who]!=t
            diff=''.join(str(k)for k in range(6) if s[3][k]!=y[3][k]) or '-'
            common=stamp,other,edge,int(same),change,diff
            if same:
                for omit in (0,1):
                    firsts.append((*common,omit,*assess(s,f,t,who,life,omit)))
            else:
                firsts.append((*common,*(['-']*7)))
    return arms,firsts


if __name__=='__main__':
    arms,singles=run()
    emit('holder.csv',CROSS,arms,'--write' in sys.argv)
    emit('marks.csv',SINGLE,singles,'--write' in sys.argv)
