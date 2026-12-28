from material import *
import json
here=Path(__file__).parent
def walk(s,g,h,policy,n,tag='shared'):
    stream=rng(s,g,policy,tag)
    d=stream.choice([-1,1])
    p=[]
    for i in range(n):
        if policy=='blind':d=stream.choice([-1,1])
        elif p and read(s,g,h,p)<read(s,g,h,p[:-1]):d=-d
        p.append(d)
    return p
def ring(policy):
    counts=Counter()
    for s in range(1,257):
        p=walk(s,1,0,policy,11)
        a=act(s,1,sum(p))[1]
        for branch,h in [('K',a),('B',0),('F',1)]:
            q=walk(s,2,h,policy,11)
            v=describe(s,2,h,q)
            z=0 if branch=='B' else v['send']
            r=describe(s,3,z,walk(s,3,z,policy,11))
            for k in ('expanded','seen','best','found_new','novel','echo'):
                counts[branch+k]+=v[k]
            counts[branch+'twice']+=v['echo'] and r['echo']
            counts[branch+'received_echo']+=v['echo'] and r['incident']==h
            counts[branch+'distinct']+=len(set(positions(q)))
            long=describe(s,2,h,walk(s,2,h,policy,22))
            counts[branch+'long_seen']+=long['seen']
            counts[branch+'long_best']+=long['best']
            counts[branch+'split_best']+=v['best'] or r['best']
    return dict(counts)
