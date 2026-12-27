"""Check every paired state and admissible choice, plus realized downstream transfers."""
from collections import Counter
from itertools import combinations
from . import world as w, origins as o, surface, check, pages
from .surface import dump,require


def actions(v):
    idle='' if v['mode']!='code' else 'NN'
    choices=[idle]
    if v['mode']!='fixed':
        choices+=[''.join(s) for s in combinations(surface.free(v),2)]
    for group in (v['letters'][0]+''.join(t) for t in combinations(v['letters'][1:],4)):
        for option in choices:
            yield (group+' '+option).strip()


def design():
    require(o.build()==w.cases(),'source mismatch')
    require(w.ORIGINS.read_text()==dump(w.cases())+'\n','noncanonical source')
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','schedule mismatch')
    jobs={c['id']:c for c in w.wave(1)}
    total=0
    for b in o.CASES:
        r=w.row(b)
        require(dump(w.present(b,'R'))==dump(w.present(b,'M')),'unequal pre-damage graph')
        if b in o.MAIN:
            x,y=r['old'],r['novel']
            require(x==r['original'][-1] and y not in r['original'],'invented or repeated')
            f=w.damage(b,'R','F')
            def fit(t):
                a=w.damage(b,'M',t)
                return o.fits(a['red'],a['blue'])
            require(fit('I')==fit('D')==(x,) and set(fit('F'))=={x,y},'damage')
            require(len(fit('S'))==2 and not set(fit('S'))&{x,y}
                    and sorted(''.join(r['switch']))==sorted(''.join(f['red']))
                    and o.shape(r['switch'],f['blue'])==o.shape(f['red'],f['blue']),'rewiring')
            possible={}
            for pair in combinations(sorted(set(o.ALPH)-set(''.join(f['blue']))),2):
                e=''.join(pair)
                possible[e]=o.fits(f['red'],f['blue'],[e])
            counts=Counter((x in tags,y in tags) for tags in possible.values())
            require(counts=={(True,False):2,(False,True):2,(True,True):1,(False,False):1}
                    and possible[r['missing']]==(x,) and possible[r['false']]==(y,)
                    and r['false'] not in r['red']+r['blue'],'ambiguous links')
        for t in w.PRIMARY if b in o.MAIN else w.EXTRA:
            c,d=[jobs[w.key(b,s+t)] for s in w.SIDES]
            v,u=c['view'],d['view']
            require(c['model']==d['model'] and dump(v)==dump(u) and surface.show(v)==surface.show(u)
                    and set(v)=={'letters','points','mode','idle_first','wire','red','blue'},'unequal views')
            base=w.damage(b,'R',t)
            require(dump(base)==dump(w.damage(b,'M',t)),'unequal damaged state')
            for code in actions(v):
                p,q=surface.evaluate(v,code),check.independent(code,u)
                require(q==dict(expr=code,**p),'different rewards')
                zn,e=w.answers(c,p)
                require(w.answers(d,q)==(zn,e),'different answer')
                change=w.splice(base,e)
                expected=sorted(v['blue']+([o.rename(r['names'],e)] if e else []))
                require(w.display(change,r['names'])==dict(red=v['red'],blue=expected),'effect')
                total+=1
    require(total==133056,'choice space')
    return total


def audit(g,h,strict=True,stores=None):
    src=pages.incoming(g,stores)
    jobs={c['id']:c for c in w.wave(g,src)}
    require(set(h)<=set(jobs) and (not strict or len(h)==w.SIZE[g]),'incomplete')
    require(sorted(r['info']['seq'] for r in h.values())==list(range(1,len(h)+1)),'nonconsecutive')
    for k,r in h.items():
        require(w.derive(jobs[k],r['info'])==r,'case mismatch')
        for a in r['tests']+[r['answer']]:
            if a['picks']:
                direct=surface.evaluate(r['view'],' '.join(a['picks']))
                require(all(a[key]==v for key,v in direct.items()),'bad score')
        if g==1:
            require(w.consequence(r)['red']==w.damage(r['case']['seed'],*r['case']['task'])['red'],'red changed')
        else:
            v=r['view']
            require(v==w.next_view(src[k]) and v['mode']=='fixed','wrong transfer')
    return dict(n=len(h),trials=sum(len(z['tests']) for z in h.values()))


if __name__=='__main__':
    import sys
    print('paired actions',design())
    for g in range(1,int(sys.argv[1])+1):
        print(audit(g,pages.replay(g)))
