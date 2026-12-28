from model import *
import csv

def history(s):
    r=Random(1000+s)
    x=start(s)
    rows=[]
    for g in range(256):
        t=r.choice([0,6,12])
        for i in range(2):
            a=body(x[0],0,t)
            x=step(x,a)
            rows.append((s,g+1,t,a,*x))
            if x[-1]==4:return rows
    return rows

def sample(seeds,file=None):
    data=[]
    for s in seeds:
        h=history(s)
        data.extend(h)
        tail=[x[4] for x in h[384:] if x[-1]<4]
        print(s,len(h),*[sum(abs(p-6)<=d for p in tail) for d in (4,1)])
    if file:
        with open(file,'w') as f:
            csv.writer(f,lineterminator='\n').writerows(data)
    return data

if __name__=='__main__':sample(range(11,19))
