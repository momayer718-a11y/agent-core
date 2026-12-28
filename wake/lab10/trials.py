from pairs import *

modes=['normal','sham','reverse','leak']
arms=['live','empty','tape','passive','blind','slow','dial','other','probe','mirror']
def trial(s,q,d,m,c,ref='',other=()):
    x=(2,q,int(m=='sham'),0)
    r=Random(3000+s)
    acts=''
    ps=[]
    signals=[]
    probe,flip=positive(x,m)
    for i in range(12):
        if x[-1]>=4:break
        v=x[0]
        if c=='other':v=other[i]
        if c=='mirror' and i:v=12-v
        a=body(v,d)
        if c=='empty':a='C'
        if c=='blind':a=r.choice('ABC')
        if c=='tape':a=ref[i] if i<len(ref) else 'C'
        if c=='probe':
            a=probe if not i else body(v).translate(str.maketrans('AB','BA')) if flip else body(v)
        x=step(x,a,m,c)
        acts+=a
        signals.append(v)
        ps.append(x[0])
    return acts,ps,signals,x[-1]==4

def metrics(a,p,v,dead):
    path=p+[p[-1]]*(12-len(p))
    hit=next((i for i,x in enumerate(path,1) if 2<=x<=10),0)
    narrow=next((i for i,x in enumerate(path,1) if 5<=x<=7),0)
    switch=next((i for i,x in enumerate(a,1) if x=='B'),0)
    return [a,'.'.join(map(str,p)),'.'.join(map(str,v)),int(dead),
            sum(abs(x-6)>4 for x in path),hit,sum(x!='C' for x in a[:hit]) if hit else -1,
            narrow,switch,int(all(2<=x<=10 for x in path[-3:]))]

header='s h b mode arm actions p signal dead lost hit cost narrow firstB end'.split()
def rows(controls):
    for s,_,i,l,j,u in pairs():
        for h,q,o in [(1,l,u),(2,u,l)]:
            for b,d in [(1,0),(2,2)]:
                ref=trial(s,q,d,'normal','live')[0]
                for m in modes:
                    alt=trial(s,o,d,m,'live')[1]
                    readings=([2]+alt+[alt[-1]]*12)[:12]
                    for c in arms[1:] if controls else arms[:1]:
                        yield [s,h,b,m,c,*metrics(*trial(s,q,d,m,c,ref,readings))]

def save(controls):
    data=list(rows(controls))
    with open('controls.csv' if controls else 'cross.csv','w') as f:
        csv.writer(f,lineterminator='\n').writerows([header,*data])
    for m in modes:
        for c in arms[1:] if controls else arms[:1]:
            sub=[x for x in data if x[0] and x[3:5]==[m,c]]
            print(m,c,*[sum(x[i] if i in [8,9,14] else bool(x[i]) for x in sub) for i in [8,9,10,12,13,14]])
if __name__=='__main__':save(False)
