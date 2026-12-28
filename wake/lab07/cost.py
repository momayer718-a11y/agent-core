from baseline import *
def decode(p):return [1 if d=='+' else -1 for d in p]
def compare():
    out={}
    for l in (here/'moves.jsonl').read_text().splitlines():
        mode,policy,s,row=json.loads(l)
        if mode=='ring':continue
        d=out.setdefault(mode+'_'+policy,Counter())
        h,q,t,long=[decode(row[k]) for k in 'OKTL']
        assert len(q)+len(t)==len(long)==24
        assert long[:12]==q
        a=read(s,3,q,t)
        b=read(s,2,h,long)
        d['third_sum']+=a
        d['long_sum']+=b
        d['third_higher']+=a>b
        d['same']+=a==b
        d['long_higher']+=a<b
        d['third_along_origin']+=sign(sum(t))*side(h)>0
        d['long_along_origin']+=sign(sum(long))*side(h)>0
    return out
if __name__=='__main__':print(json.dumps(compare(),indent=2))
