"""Build both worlds from separately auditable histories. No study metadata enters a gate."""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import random
import sys

from .. import world as prior, pages as archive, first, authorship as au
from ..surface import dump,require
from ..yesterday import digits

HERE=Path(__file__).resolve().parent
VERSION='twins-1'
ALPH='0123456789'
MAIN=tuple(range(1,19))
CASES=tuple(range(1,25))
NATURAL=((1,'02-PA','02-PB'),(2,'01-OA','01-KA'),(2,'09-PA','09-RB'),
         (2,'10-CB','10-PB'),(2,'14-PB','14-FA'))
CUTS=tuple('0'+''.join(t) for t in combinations(ALPH[1:],4))


def rng(tag):
    return random.Random(VERSION+':'+str(tag))


def perm(tag,seq):
    out=list(seq)
    rng(tag).shuffle(out)
    return out


def pair(a,b):
    return ''.join(sorted((a,b)))


def same(z,e):
    return (e[0] in z)==(e[1] in z)


@lru_cache(None)
def compatible(edges):
    return tuple(z for z in CUTS if all(same(z,e) for e in edges))


def fits(*parts):
    return compatible(tuple(sorted(set().union(*parts))))


def digit_edges(b,marks):
    return prior.print_edges(marks,prior.layout(b)['names'][3])


def attempts(k,x,h,g):
    b=int(k[:2])
    return [digits(b,prior.decode(k,dict(case=r['case'],answer=act))) for r in (x[k],h[k])[:g]
            for act in r['tests']+[r['answer']] if act['picks']]


def options(k,x,h):
    q=au.find(k,x,h)
    if not q['full'] or not q['has_parent'] or len(q['common'])!=1:
        return None
    b=q['b']
    red,blue=[digit_edges(b,q[c]) for c in ('M','N')]
    z=digits(b,q['y'])
    require(fits(red,blue)==(z,),'not unique')
    after={e:fits(red,set(blue)-{e}) for e in sorted(set(blue)-set(red))}
    if set(map(len,after.values()))!={1,2}:
        return None
    ambiguous=[e for e,sol in after.items() if len(sol)==2]
    if len(ambiguous)!=1:
        return None
    missing=ambiguous[0]
    rival=next(v for v in after[missing] if v!=z)
    previous=attempts(k,x,h,2)
    if rival in previous:
        return None
    easy=perm(k+' easy',[e for e in after if len(after[e])==1])[0]
    return dict(source=k,old=z,novel=rival,original=previous,red=red,blue=blue,
                missing=missing,easy=easy,local=q['local'])


def shape(red,blue):
    # Degree <= 1 in each colour, so components are alternating paths or cycles.
    rem=set(ALPH)
    out=[]
    while rem:
        a={min(rem)}
        while True:
            more=set.union(a,*(set(e) for e in red+blue if a&set(e)))
            if a==more:
                break
            a=more
        rem-=a
        out.append((len(a),sum(e[0] in a for e in red),sum(e[0] in a for e in blue)))
    return sorted(out)


def pairings(seq):
    if not seq:
        yield []
    else:
        for v in seq[1:]:
            for rest in pairings([t for t in seq[1:] if t!=v]):
                yield [seq[0]+v]+rest


def swap_red(b,red,blue,z,y):
    signature=shape(red,blue)
    candidates=[]
    for alt in pairings(sorted(''.join(red))):
        match=fits(alt,blue)
        if (len(match)==2 and z not in match and y not in match
                and shape(alt,blue)==signature):
            candidates.append(alt)
    return (min(perm(f'{b} switched',candidates),key=lambda q:len(set(q)-set(red)))
            if candidates else None)


def assemble(b,rail,goal):
    # This path has neither partition nor agent input. It uses only a target matching.
    if not goal:
        return [],0
    rand=rng(f'{b} assemble {rail}')
    for attempt in range(1,300001):
        p=rand.sample(ALPH,8)
        actual=sorted(pair(p[j],p[j+1]) for j in range(0,8,2))
        if actual==goal:
            return actual,attempt
    raise ValueError('no joint state')


def rename(names,word):
    return ''.join(sorted(names[int(c)] for c in word))


def cut(names,z):
    q=rename(names,z)
    return q if '0' in q else ''.join(c for c in sorted(names) if c not in q)


def pick_names(b,z,y):
    for step in range(1,1000):
        cand=''.join(perm(f'{b} ids {step}',ALPH))
        if y is None or (cut(cand,z)<cut(cand,y))==(b<=9):
            return cand
    raise ValueError('cannot balance order')


def complete(b,row):
    row=dict(row,seed=b)
    current=dict(red=row['red'],blue=row['blue'])
    if b not in range(19,24):
        second={}
        draws={}
        for name,marks in current.items():
            second[name],draws[name]=assemble(b,name,marks)
        row['draws']=draws
    else:
        second=row.pop('alternative')
    require(dump(current)==dump(second),'two worlds differ before damage')
    row['matched']=second
    row['names']=pick_names(b,row['old'],row.get('novel'))
    row['later']=''.join(perm(f'{b} later','ABCDEFGHJK'))
    return row


def main_case(b,x,h):
    pool=[]
    for k in sorted(t for t in h if t[:2]==f'{b:02}' and t[3]!='Z'):
        r=options(k,x,h)
        if not r:
            continue
        blue=sorted(set(r['blue'])-{r['missing']})
        switched=swap_red(b,r['red'],blue,r['old'],r['novel'])
        if switched is None:
            continue
        free=sorted(set(ALPH)-set(''.join(blue)))
        extra=[''.join(t) for t in combinations(free,2)]
        fake=[e for e in extra if e not in r['red']+r['blue'] and fits(r['red'],blue,[e])==(r['novel'],)]
        if not fake:
            continue
        r.update(switch=switched,false=perm(k+' foil',fake)[0])
        pool.append(r)
    require(pool,'no route for '+str(b))
    chosen=min(perm(f'{b} choice',pool),key=lambda r:r['source'][3] not in 'KC')
    return complete(b,dict(chosen,pool=[r['source'] for r in pool],kind='paired'))


def natural(b,g,k,j,x,h):
    recs=(x,h)[g-1]
    p=int(k[:2])
    require(p==int(j[:2]),'different base')
    def side(key):
        r=recs[key]
        require(g==2 or first.describe(key,r)['local'],'bypass')
        return dict(red=[],blue=digit_edges(p,prior.outcome(p,r))),attempts(key,x,h,g)
    now,a=side(k)
    other,c=side(j)
    require(a[-1] not in c and c[-1] not in a,'shared past')
    return complete(b,dict(kind='collision',source=k,other=j,gen=g,old=a[-1],original=a,
                different=c[-1],also=c,alternative=other,missing=perm(k+' single',now['blue'])[0],**now))


def witness(x,h):
    k='07-KB'
    q=au.find(k,x,h)
    red,blue=[digit_edges(7,q[c]) for c in ('M','N')]
    z=digits(7,q['y'])
    require(z=='05679' and digits(7,q['x'])=='05689','wrong example')
    require(all(fits(red,set(blue)-{e})==(z,) for e in blue),'ambiguous')
    return complete(24,dict(kind='witness',source=k,old=z,original=attempts(k,x,h,2),
                            red=red,blue=blue,missing=perm('witness',blue)[0]))


def build():
    x,h=archive.replay(1),archive.replay(2)
    all_rows=[main_case(b,x,h) for b in MAIN]
    all_rows+=[natural(i,g,k,j,x,h) for i,(g,k,j) in enumerate(NATURAL,19)]
    all_rows.append(witness(x,h))
    return {str(r['seed']):r for r in all_rows}


if __name__=='__main__':
    rows=build()
    path=HERE/'origins.json'
    body=dump(rows)+'\n'
    if '--write' in sys.argv:
        path.write_text(body)
    require(path.read_text()==body,'origin replay mismatch')
    print('twins',len(rows),[(v['source'],v['old'],v.get('novel'),v['missing']) for v in rows.values()])
