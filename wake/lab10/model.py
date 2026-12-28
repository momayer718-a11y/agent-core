from random import Random

def start(s):
    r=Random(s)
    return (r.randint(3,9),r.randint(3,9),0,0)

def step(x,a,mode='normal',cut=''):
    p,q,z,k=x
    if k>=4:return x
    p=max(0,min(12,p+(3 if mode!='reverse' else -3)*{'A':1,'B':-1,'C':0}[a]-2*(mode=='leak')))
    if cut!='slow':q+=(p>q)-(p<q)
    if cut!='passive':p+=(q>p)-(q<p)
    return p,q,(z+(cut!='dial'))%7,(k+1 if p in (0,12) else 0)

def body(p,d=0,t=6):
    return 'A' if p<t-d else 'B' if p>t+d else 'C'

def positive(x,mode):
    # probe once, infer from observed change
    a='A' if x[0]<=6 else 'B'
    y=step(x,a,mode)
    flip=(y[0]-x[0])*(1 if a=='A' else -1)<0
    return a,flip

if __name__=='__main__':
    for m in ['normal','reverse','sham','leak']:
        for p in (2,10):
            for q in range(13):
                assert positive((p,q,0,0),m)[1]==(m=='reverse')
    print('104')
    for s in (201,202):print(s,start(s))
