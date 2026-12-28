"""Enumerate all actions in every possible condition, independent of what survives."""
from collections import Counter
from itertools import combinations
from . import world as w, origins as o, surface, check, pages
from .surface import dump,require


def actions(v):
    choices=['NN']+[''.join(pair) for pair in combinations(surface.free(v),2)]
    for rest in combinations(v['letters'][1:],4):
        for e in choices:
            yield v['letters'][0]+''.join(rest)+' '+e


def all_prices(b,g,edge):
    return ('FX','PX') if g<13 else ('FXW','FXN')


def design(full=True):
    require(o.build()==w.cases(),'source mismatch')
    require((w.HERE/'origins.json').read_text()==dump(w.cases())+'\n','noncanonical source')
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','schedule mismatch')
    require(sum(w.SIZE.values())==w.MAX==924,'visit count')
    for a in w.STAGES:
        require(sum(len(w.order(g)) for g in w.waves(a))==w.SIZE[a],'roster')
    n=0
    for b in w.SEEDS:
        r=w.row(b)
        require(len({w.names(b,g) for g in range(1,14)})==13 and
                {w.model(b,g) for g in range(1,10)}==set(w.MODELS),'rotation')
        for g in range(1,14):
            require(g==1 or w.model(b,g)!=w.model(b,g-1),'unchanged model')
            require({t for bb,t in w.order(g) if b==bb}==set(w.COLD if g<13 else w.HOT),'cells')
            for e in [None]+list(r['code']):
                seen={}
                for t in (w.COLD if g<13 else w.HOT):
                    v=w.panel(b,g,t,e)
                    require(set(v)=={'letters','blue','red','fee','points','idle_first','input'}
                            and v['fee']==int(g<13 and t[0]=='P') and
                            v['points']==int(g==13 and (t[0]=='L' or t[-1] in 'WE')) and
                            w.decode(b,g,v['input'])==e,'leak or intervention')
                    level=(v['points'],v['fee'])
                    seen.setdefault(level,v)
                    require(dump(seen[level])==dump(v),'hidden label')
                first,last=[w.panel(b,g,t,e) for t in all_prices(b,g,e)]
                require(set(k for k in first if first[k]!=last[k])=={'points' if g==13 else 'fee'},
                        'unmatched controls')
                if not full:
                    continue
                for v in seen.values():
                    scores=Counter()
                    good=[]
                    for expr in actions(v):
                        q=surface.evaluate(v,expr)
                        require(check.independent(expr,v)==dict(expr=expr,**q),'scoring disagreement')
                        z,edge=w.answers(dict(seed=b,gen=g),q)
                        require(w.rename(b,g,edge)==(None if expr.endswith('NN') else expr[-2:]),'renaming')
                        kept=lambda x: int((x[0] in z)==(x[1] in z)) if x else 0
                        reward=sum(map(kept,r['red']+r['blue']+[e,edge]))*v['points']
                        require(q['score']==20+reward-v['fee']*int(bool(edge)),'inverted score')
                        scores[q['score']]+=1
                        if q['score']==28+bool(e):
                            good.append((w.group(b,z),edge))
                        n+=1
                    if not v['points']:
                        require(scores==({19:756,20:126} if v['fee'] else {20:882}),'dormant utility')
                    else:
                        effect=w.effect(b,e)
                        expected={'X','Y'} if effect in ('XY','Ø') else set() if effect=='-' else {effect}
                        require({z for z,x in good}==expected and len(good)==3*len(expected),'unintended cue')
    require(n==(2247336 if full else 0),'condition count')
    return n


def audit(a,h,strict=True,stores=None):
    links=pages.incoming(a,stores)
    left=set(h)
    for g in w.waves(a):
        if g!=w.waves(a)[0]:
            links=w.advance(g,h)
        cases=w.wave(g,links)
        done=True
        for c in cases:
            k=c['id']
            if k not in h:
                done=False
                continue
            r=h[k]
            require(w.derive(c,r['info'])==r,'wrong input or receipt')
            left.remove(k)
            for test in r['tests']+[r['answer']]:
                if test['picks']:
                    ans=surface.evaluate(c['view'],test['expr'])
                    require(dict(expr=test['expr'],**ans)==test,'inconsistent score')
        if not done:
            break
    require(not left and (not strict or len(h)==w.SIZE[a]),'gaps or extras')
    return len(h)


if __name__=='__main__':
    print('exhaustive plan',design())
