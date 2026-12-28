"""Post hoc diagnostic counterexamples; no new visits."""
from check import start,walk,advantage,loss
for s in (31,72):
    u=start(s)
    # Meter disconnected from soil. Opposite entrance observations only.
    for route in ('TTT','OOO'):
        seen=[(a,1 if a=='T' else 2) for a in route]
        assert advantage(u)<0
        print(s,seen,'fixed full costs',u,'truth',advantage(u)>0)
    # Same entrance readings throughout even with working compaction.
    print(s,'T only advantage by time',[advantage(u)]+[advantage(v) for _,v in walk(u,'TTT')])
    assert advantage(walk(u,'TTT')[0][1])<=0<advantage(walk(u,'TTT')[-1][1])
for rule in ['T','O','min']:
    gaps=[]
    for v in [(5,9),(9,5)]:
        a=('T' if v[0]<v[1] else 'O') if rule=='min' else rule
        gaps.append(loss(v,a*3))
    print(rule,gaps)
    assert sum(gaps)==(0 if rule=='min' else 8)
