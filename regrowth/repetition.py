"""Exploratory cross-model recurrence. Empty actions never count as an invented solution."""
import ast,copy,json,sys
from itertools import combinations
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
from . import environments as e,history,geometry,criteria
from commons import observe,panel,raw
from .environments import MODELS,BLOCKS,dump,digest,check

LEVELS=('bare','action','route','typed','role','shape','triple','function','result','constant')


def code(node):
    return ast.unparse(node)


class Blank(ast.NodeTransformer):
    def __init__(self):
        self.named={}

    def visit_Name(self,node):
        if node.id not in e.KEYS+'t' or len(node.id)!=1:
            return node
        return ast.Name(id=self.named.setdefault(node.id,'V'+str(len(self.named))),ctx=ast.Load())


def flatten_mapping(expr):
    return code(Blank().visit(panel.parse(expr)))


def trivial(node):
    return isinstance(node,(ast.Constant,ast.Name))


def triples(tree):
    for sub in ast.walk(tree):
        if isinstance(sub,ast.expr) and not trivial(sub):
            selected={n.id for n in ast.walk(sub) if isinstance(n,ast.Name)}&set(e.KEYS)
            if len(selected)>=3:
                yield code(sub)


@lru_cache(1)
def probes():
    """Mixed heights, widths, offset poles and several exact contacts; 20 x 41."""
    r=e.rng('shape-probe',0)
    panels=[]
    for k in range(20):
        rows={z:[] for z in e.KEYS+'t'}
        for j in range(41):
            u,v,w=r.randint(-16,16),r.randint(1,14),r.randint(-15,15)
            x,y,z=r.randint(-31,28),r.randint(0,35),r.randint(-20,27)
            a,b,c=r.randint(2,10),r.randint(1,9),r.randint(1,8)
            p,q=r.randint(12,30),r.randint(10,25)
            if k>=16:
                p,q=24,24
                x=u+(-1)**j*(12-a+k-17)
                z=w+(-1)**k*(12-c+(j%3)-1)
            for key,n in zip(e.KEYS+'t',(x,y,z,a,b,c,u,v,w,p,q,(k+j)%2,j+1),strict=True):
                rows[key].append(n)
        panels.append(rows)
    return panels


@lru_cache(5000)
def functional(expr):
    rows=probes()
    try:
        values=tuple(tuple(raw.span_eval(expr,r,{})[0]) for r in rows)
    except (ValueError,KeyError,TypeError,ArithmeticError,RecursionError,OverflowError,SyntaxError):
        return ''
    if len({x for row in values for x in row})<2:
        return ''
    if any(all(list(row)==r[z] for r,row in zip(rows,values,strict=True)) for z in e.KEYS+'t'):
        return ''
    normalize=[[int(x) if x==int(x) else x for x in row] for row in values]
    return digest(normalize)


def profile(row):
    stems={k:set() for k in LEVELS}
    alias=row['key']['roles']
    inverse={v:k for k,v in alias.items()}
    verbs=[]
    route=[]
    for args,msg,kind in row['ops']:
        if kind in ('sense','calc'):
            verbs.append(kind)
        if kind=='sense':
            use=''.join(inverse[k] for k in args[2:]) if len(args)>2 else e.KEYS+'t'
            route.append(('sense',int(args[1]),use))
        if kind not in ('calc','formula'):
            continue
        original=' '.join(args[1:])
        tree=criteria.translation(original,alias)
        expr=code(tree)
        if kind=='calc':
            route.append(('calc',expr))
        if trivial(tree):
            continue
        stems['typed'].add(code(panel.parse(original)))
        stems['role'].add(expr)
        stems['shape'].add(flatten_mapping(expr))
        stems['triple'].update(triples(tree))
        test=functional(expr)
        if test:
            stems['function'].add(test)
    if verbs:
        stems['action'].add(tuple(verbs))
        stems['route'].add(tuple(route))
    v=row['answer'].get('value')
    if v is not None:
        stems['constant' if len(set(v))==1 else 'result'].add(tuple(v))
    if len(row['ops'])==2 and v is None:
        stems['bare'].add('end')
    return stems


def comparison(profiles):
    arm=defaultdict(Counter)
    by_pair=defaultdict(Counter)
    overlaps=[]
    for case in 'ABCD':
        for j,m in combinations(MODELS,2):
            for i in range(BLOCKS):
                left=profiles.get((i,case,j))
                if not left:
                    continue
                for delta in range(BLOCKS):
                    k=(i+delta)%BLOCKS
                    right=profiles.get((k,case,m))
                    if not right:
                        continue
                    label='offset' if delta else 'matched'
                    tag=j+' '+m
                    values=Counter(pairs=1)
                    for level in LEVELS:
                        common=left[level]&right[level]
                        values[level+'_both']=int(bool(left[level]) and bool(right[level]))
                        values[level]=int(bool(common))
                        if not delta and common and level in ('role','triple','function','result'):
                            overlaps.append(dict(arm=case,seed=i,models=[j,m],level=level,found=sorted(common)))
                    for key in ('all '+label,case+' '+label):
                        arm[key].update(values)
                    by_pair[tag+' '+label].update(values)
    return dict(pairs=dict(arm),by_model_pair=dict(by_pair),overlaps=overlaps)


def independent_seeds(profiles):
    result=defaultdict(Counter)
    appearance=defaultdict(lambda:defaultdict(set))
    for (seed,arm,m),thing in profiles.items():
        for level,sig in thing.items():
            for key in sig:
                appearance[level][key].add((seed,arm,m))
    examples=[]
    for level,items in appearance.items():
        for sig,sources in items.items():
            seeds=len(set(s[0] for s in sources))
            models=len(set(s[2] for s in sources))
            arms=len(set(s[1] for s in sources))
            across=any(a[0]!=b[0] and a[2]!=b[2] for a,b in combinations(sorted(sources),2))
            result[level].update(distinct=1,across_seeds=int(seeds>1),across_models=int(models>1),
                                 across_both=int(across),across_arms=int(arms>1))
            if len(sources)>1 and level not in ('action','route','bare','constant'):
                examples.append(dict(level=level,pattern=sig,instances=len(sources),seeds=seeds,models=models,
                                     arms=arms,across=across,where=sorted(sources)))
    return dict(counts=dict(result),patterns=sorted(examples,key=lambda a:(a['level'],-a['instances'],str(a['pattern']))))


def within_model(profiles):
    pairs=defaultdict(Counter)
    for m in MODELS:
        for one,two in combinations('ABCD',2):
            for i in range(BLOCKS):
                f=profiles.get((i,one,m))
                g=profiles.get((i,two,m))
                if not f or not g:
                    continue
                values=Counter(pairs=1)
                for layer in LEVELS:
                    values[layer+'_both']=int(bool(f[layer]) and bool(g[layer]))
                    values[layer]=int(bool(f[layer]&g[layer]))
                pairs[one+two].update(values)
                pairs[one+two+' '+m].update(values)
    return dict(pairs)


def report(rows):
    profiles={(r['seed'],r['arm'],r['model']):profile(r) for r in rows if not r['phase']}
    return dict(**comparison(profiles),same_model=within_model(profiles),recurrence=independent_seeds(profiles))


if __name__=='__main__':
    root,gate=map(lambda p:Path(p).resolve(),sys.argv[1:3])
    result=report(history.gather(root,gate,phase=0))
    if '--full' in sys.argv:
        print(dump(result))
    else:
        print('non-independent same-input pairs',result['pairs'].get('all matched',{}))
        print('repeated expressions',result['recurrence']['counts'].get('role',{}))
