"""Exploratory neighboring predicates; never substitutes for the locked primary score."""
import ast
from collections import Counter,defaultdict
from itertools import combinations
from . import criteria,environments as e
from commons.panel import Grid

AXES=('xuap','yvbq','zwcq')
ALL={}
for op in ('<=','<'):
    for variant,coefficient in [('inside',1),('center',0),('touch',-1)]:
        values=[]
        for pos,mid,half,width in criteria.COORDS:
            gap=2*abs(pos-mid)+coefficient*2*half-width
            values.append(int(gap<=0 if op=='<=' else gap<0))
        ALL[tuple(values)]=variant+op
e.check(len(ALL)==6,'unidentified predicate')


def probe(expr):
    detected=defaultdict(set)
    for node in ast.walk(expr):
        if not isinstance(node,ast.expr):
            continue
        refs={a.id for a in ast.walk(node) if isinstance(a,ast.Name)}&set(e.KEYS+'t')
        for chars in AXES:
            simple=refs==set(chars[:2]+chars[3])
            if not simple and refs!=set(chars):
                continue
            data={k:criteria.GRID['columns'][j] for k,j in zip(chars,criteria.AXES,strict=True)}
            try:
                ans=Grid(dict(criteria.GRID,columns=data),{}).ev(node)
            except (ValueError,ArithmeticError,AttributeError,RecursionError):
                continue
            label=ALL.get(tuple(ans),'')
            if label and simple==label.startswith('center'):
                detected[chars[0]].add(label)
    out={k+' '+v for k,vals in detected.items() for v in vals}
    for other in ('z','y'):
        out.update('x'+other+' '+v for v in detected['x']&detected[other])
    return out


def labels(r):
    out=set()
    for args,_,kind in r['ops']:
        if kind in ('calc','formula'):
            tree=criteria.translation(' '.join(args[1:]),r['key']['roles'])
            out.update(probe(tree))
    return out


def report(rows):
    data={}
    by=defaultdict(Counter)
    examples=[]
    for r in rows:
        if r['phase']:
            continue
        i,a,m=r['seed'],r['arm'],r['model']
        marks=labels(r)
        data[i,a,m]=marks
        bits=Counter(n=1,x=int(any(t.startswith('x ') for t in marks)))
        bits.update(marks)
        for key in ('all',a,m):
            by[key].update(bits)
        if bits['x']:
            examples.append(dict(seed=i,arm=a,model=m,marks=sorted(marks)))
    repeat=defaultdict(Counter)
    joint=[]
    for (i,a,m),f in data.items():
        for n in e.MODELS[e.MODELS.index(m)+1:]:
            for j in range(e.BLOCKS):
                if (j,a,n) not in data:
                    continue
                g=data[j,a,n]
                shared=f&g
                evidence=Counter(n=1)
                for prefix in ('x','xy','xz'):
                    check=lambda z:any(t.startswith(prefix+' ') for t in z)
                    evidence[prefix+'_any']=int(check(f) and check(g))
                    evidence[prefix+'_same']=int(check(shared))
                repeat['matched' if i==j else 'offset'].update(evidence)
                if i==j and evidence['x_any']:
                    joint.append(dict(seed=i,arm=a,models=[m,n],left=sorted(f),right=sorted(g),
                                      common=sorted(shared)))
    return dict(by=dict(by),repetition=dict(repeat),joint=joint,examples=examples)
