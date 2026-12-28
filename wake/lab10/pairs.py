from history import *

def pair(s):
    if not s:return (0,6,0,1,0,11)
    groups={}
    for i,row in enumerate(history(s),1):
        p,q,z,k=row[4:]
        if 3<=p<=9:groups.setdefault(p,{}).setdefault(q,i)
    options=[(min(g)-max(g),p,g[min(g)],min(g),g[max(g)],max(g)) for p,g in groups.items() if len(g)>1]
    if options:return (s,*min(options)[1:])

def pairs():
    return [x for s in [0,*range(101,133)] if (x:=pair(s))]

if __name__=='__main__':
    h=sample(range(101,133),'hold.csv')
    print(len(h),sum(x[-1]==4 for x in h),len(pairs())-1)
    for d in [4,1]:
        print(sum(x[1]>192 and abs(x[4]-6)<=d for x in h))
    with open('pairs.csv','w') as f:csv.writer(f,lineterminator='\n').writerows(pairs())
