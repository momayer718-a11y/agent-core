from ground import *
def encode(p):
    return ''.join('+' if d==1 else '-' for d in p)
def ledger():
    totals=Counter()
    for policy in ('blind','slope'):
        for s in range(1,257):
            def run(g,h,n=12):
                return walk(s,g,h,policy,n)
            p=run(1,0,11)
            row={'O':p}
            for b,h in [('K',act(s,1,sum(p))[1]),('B',0),('F',1)]:
                q=run(2,h,11)
                row[b]=q
                row[b+'3']=run(3,0 if b=='B' else act(s,2,sum(q))[1],11)
                row[b+'L']=run(2,h,22)
            yield ['ring',policy,s,{k:encode(x) for k,x in row.items()}]
            for mode in ('natural','forced'):
                h=opening(s) if mode=='forced' else run(1,[])
                q=run(2,h)
                u=run(2,[])
                m=[-d for d in h]
                j=s%256+1
                other=walk(j,2,opening(j) if mode=='forced' else walk(j,1,[],policy,12),policy,12)
                t=run(3,q)
                c=run(3,u)
                x=run(3,other)
                row=dict(O=h,K=q,B=u,M=run(2,m),T=t,C=c,X=x,L=run(2,h,24))
                if policy=='slope' and mode=='forced':
                    if t!=c:
                        i=next(i for i in range(12) if t[i]!=c[i])
                        y=read(s,3,q,t)-read(s,3,u,c)
                        totals['first_action_'+str(i+1)]+=1
                        totals['yield_delta_'+str(y)]+=1
                        totals['side_change']+=sign(sum(t))!=sign(sum(c))
                        assert any(read(s,3,q,t[:k])!=read(s,3,u,c[:k]) for k in range(i+1))
                    totals['versus_other']+=t!=x
                yield [mode,policy,s,{k:encode(v) for k,v in row.items()}]
    print('forced slope T versus C and X',totals)
def data():
    return ''.join(json.dumps(x,separators=(',',':'))+'\n' for x in ledger())
if __name__=='__main__':(here/'moves.jsonl').write_text(data())
