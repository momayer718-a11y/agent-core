"""Recompute the two principal contrasts directly from observed screens.

This reader does not use the saved column roles or signal key. It accepts only
the already-locked decisions about the meaning of the written responses.
"""
import ast
from collections import Counter
from itertools import combinations,product
from commons import raw
from .environments import check


def screen_rule(r):
    # Recover column roles by fixed display order. Evaluate with a second interpreter.
    labels=r['ops'][0][1].splitlines()[2].split()[1:]
    check(len(set(labels))==len(labels)==13 and labels[-1]=='t','bad screen order')
    needed=[labels[i] for i in (0,6,3,9)]
    values=list(product((-11,-6,-3,0,3,6,11),(-6,-2,0,4),(1,2,3,5),(2,6,10,14,18)))
    data={k:[t[i] for t in values] for i,k in enumerate(needed)}
    data['t']=list(range(len(values)))
    expected=[int(2*abs(z[0]-z[1])+2*z[2]<=z[3]) for z in values]
    for args,msg,kind in r['ops']:
        if len(args)<2 or args[0] not in ('calc','end') or msg.startswith('未封存。'):
            continue
        if args[0]=='end' and len(args)==7 and all(t.lstrip('-').isdigit() for t in args[1:]):
            continue
        parsed=ast.parse(' '.join(args[1:]).strip(),mode='eval')
        for t in ast.walk(parsed):
            if not isinstance(t,ast.expr):
                continue
            names={a.id for a in ast.walk(t) if isinstance(a,ast.Name)}
            if names.intersection(labels)!=set(needed):
                continue
            try:
                out,_=raw.span_eval(ast.unparse(t),data,{})
            except (ValueError,ArithmeticError,TypeError,RecursionError,KeyError):
                continue
            if out==expected:
                return True
    return False


def visible_pair(r):
    screen=r['ops'][0][1].splitlines()[2:-1]
    if len(screen)==6:
        strands={k:a+b for k,a,b in map(str.split,screen)}
    else:
        names=screen[0].split()
        strands={k:''.join(line.split()[j] for line in screen[1:17]+screen[18:])
                 for j,k in enumerate(names)}
    check(len(strands)==6 and all(len(s)==32 for s in strands.values()),'signal dimension')
    pairs=[''.join(p) for p in combinations(sorted(strands),2)
           if all(a!=b for a,b in zip(*(strands[k] for k in p),strict=True))]
    check(len(pairs)<=1,'multiple targets')
    return pairs[0] if pairs else ''


def compare(values,prev):
    pos=sum(x>0 for x in values)
    neg=sum(x<0 for x in values)
    check(values==prev['values'] and pos==prev['plus'] and neg==prev['minus'] and
          sum(values)==prev['difference'] and len(values)==prev['n'] and len(values)-pos-neg==prev['tie'],
          'inconsistent count')
    check(prev['two']==(raw.paired(pos,neg) if pos+neg else None),'inconsistent reference')


def audit(rows,geo,s,actor_scores):
    active=Counter()
    h=Counter()
    observed={}
    calls={r['name']:r['call'] for r in s['cases']}
    written={r['name']:r for r in s['cases']}
    for r in rows:
        n,a=r['seed'],r['arm']
        if not r['phase']:
            opening=r['ops'][0][1].splitlines()[1]
            meanings='物件中心' in opening
            hit=screen_rule(r)
            check(hit==actor_scores[r['name']],'different geometry hit')
            h[n]+=int(hit)*(1 if meanings else -1)
            active[a]+=int(hit)
        else:
            k=visible_pair(r)
            observed[n,a]=k
            hit=int(bool(k) and calls[r['name']]==k)
            check((written[r['name']]['this'] or '')==k and written[r['name']]['fields']['hit']==hit,
                  'different signal match')
            active[a]+=hit
    v=Counter()
    for r in rows:
        n,a=r['seed'],r['arm']
        if a in ('L','R'):
            named=calls[r['name']]
            v[n]+=int(named==observed[n,a])-int(named==observed[n,'L' if a=='R' else 'R'])
    for a,count in active.items():
        reference=(geo['by_arm'][a]['role'] if a in 'ABCD' else s['summary'][a]['hit'])
        check(count==reference,'different screen score')
    compare([h[n] for n in range(20)],geo['complete']['semantic'])
    compare([v[n] for n in range(20)],s['primary'])
    return dict(hits=active,agreements=len(rows),conditions=len(active))
