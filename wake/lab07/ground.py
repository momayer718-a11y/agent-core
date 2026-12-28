from baseline import *
def ground(policy,forced):
    c=Counter()
    for s in range(1,257):
        def run(g,h,n=12):
            return walk(s,g,h,policy,n)
        h=opening(s) if forced else run(1,[])
        f=side(h)
        c['neutral']+=not f
        q=run(2,h)
        u=run(2,[])
        m=[-d for d in h]
        v=run(2,m)
        j=s%256+1
        other=walk(j,2,opening(j) if forced else walk(j,1,[],policy,12),policy,12)
        assert len(other)==len(q)
        t=run(3,q)
        for b,history,p in [('K',h,q),('M',m,v),('B',[],u),('T',q,t),
                            ('X',other,run(3,other)),('C',u,run(3,u)),('L',h,run(2,h,24))]:
            r=describe(s,2,history,p)
            c[b+'align']+=f*r['end']
            c[b+'gain']+=r['gain']>0
            c[b+'yield']+=r['yield_end']
            c[b+'contact']+=r['contact'] is not None
            c[b+'follow']+=side(history)*r['end']
        c['changed_side']+=sign(sum(q))!=sign(sum(v))
        c['changed_path']+=q!=v
        c['changed_middle']+=q!=u
        c['changed_third']+=t!=run(3,u)
        c['chain']+=q!=u and t!=run(3,u)
        c['before']+=q[0]!=v[0]
        for i in range(12):
            if read(s,2,h,q[:i])!=read(s,2,m,q[:i]):break
            assert q[i]==v[i]
    return dict(c)
if __name__=='__main__':
    print(json.dumps({k:{p:ground(p,k=='forced') for p in ('blind','slope')} for k in ('natural','forced')},indent=2))
