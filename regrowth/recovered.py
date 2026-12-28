"""Post hoc check of the old existential test spelled as an any reduction."""
import ast,copy
from collections import Counter
from itertools import product
from commons import panel,raw
from . import history,pairs,criteria,repetition,environments as e
from .environments import check

SHORT='any('+pairs.BELT+')'
ORIGINAL=pairs.ORIGINAL
SHORT_TREE=ast.dump(panel.parse(SHORT))
OLD_TREE=ast.dump(panel.parse(ORIGINAL))


class Substitute(ast.NodeTransformer):
    def __init__(self,expr):
        self.expr=expr
        self.n=0

    def visit_Call(self,node):
        if ast.dump(node)==SHORT_TREE:
            self.n+=1
            return panel.parse(self.expr)
        return self.generic_visit(node)


def replace(t,term):
    transform=Substitute(term)
    out=transform.visit(copy.deepcopy(t))
    check(transform.n,'no matching clause')
    return out


def test_bank():
    bank=list(repetition.probes())
    for i in range(e.BLOCKS):
        bank.extend(history.split_rows(e.geometry(i,'A')[0]))
    # Exact controlled paths have no, one, several and all valid frames.
    for valid in [set(),{0},{40},{9},{0,1,31,40},set(range(41))]:
        row={k:[0]*41 for k in e.KEYS+'t'}
        row.update(t=list(range(1,42)),x=[3 if j in valid else 4 for j in range(41)],
                   y=[-3]*41,z=[20]*41,a=[1]*41,b=[1]*41,c=[1]*41,p=[8]*41,q=[8]*41)
        bank.append(row)
    return bank


def readings(code,bank):
    try:
        return tuple(tuple(raw.span_eval(code,r,{})[0]) for r in bank)
    except (ValueError,ArithmeticError,TypeError,KeyError,RecursionError):
        return None


def rollup(t,view):
    vector=panel.Grid(view,{}).ev(t)
    n=view['span']
    return [vector[i:i+n] for i in range(0,len(vector),n)]


def case(r,t,j,kind):
    view=e.geometry(r['seed'],'A')[0]
    standard=rollup(t,view)
    older=rollup(replace(t,ORIGINAL),view)
    check(older==standard,'old and new functions diverged')
    values={k:rollup(replace(t,k),view) for k in ('0','1')}
    changed={k:[i+1 for i,(x,y) in enumerate(zip(standard,v,strict=True)) if x!=y] for k,v in values.items()}
    entered=r['answer'].get('value')
    same=bool(entered) and all(len(set(a))==1 and a[0]==b for a,b in zip(standard,entered,strict=True))
    return dict(seed=r['seed'],arm=r['arm'],model=r['model'],ordinal=j,kind=kind,
                entire=int(ast.dump(t)==SHORT_TREE),equal_after_replacing=True,changed=changed,
                matches_submission=same,mode=r['answer']['mode'])


def report(rows):
    vectors=0
    for n in range(1,9):
        for bits in product((0,1),repeat=n):
            check(max(1 if bit else 0 for bit in bits)==int(any(bits)),'reduction difference')
            vectors+=1
    bank=test_bank()
    truth=readings(ORIGINAL,bank)
    check(truth and truth==readings(SHORT,bank),'incompatible definition')
    for alternative in ('sum('+pairs.BELT+')','last('+pairs.BELT+')','first('+pairs.BELT+')',
                        'any('+pairs.FLAT+')','any('+pairs.BELT.replace('<=','<')+')'):
        other=readings(alternative,bank)
        check(other and other!=truth,'probe cannot separate neighboring tests')
    goal=repetition.functional(ORIGINAL)
    check(goal,'invalid reference')
    stats=Counter()
    cases=[]
    outputs=[]
    for r in rows:
        if r['phase']:
            continue
        for j,(args,_,kind) in enumerate(r['ops'],1):
            if kind not in ('calc','formula'):
                continue
            t=criteria.translation(' '.join(args[1:]),r['key']['roles'])
            stats['programs']+=1
            stats['old_exact']+=int(ast.dump(t)==OLD_TREE)
            if any(ast.dump(n)==SHORT_TREE for n in ast.walk(t) if isinstance(n,ast.Call)):
                cases.append(case(r,t,j,kind))
            if repetition.functional(ast.unparse(t))==goal:
                stats['initial_grid']+=1
                if readings(ast.unparse(t),bank)==truth:
                    outputs.append(dict(seed=r['seed'],arm=r['arm'],model=r['model'],ordinal=j,
                                        kind=kind,normalized=ast.unparse(t),exact_any=ast.dump(t)==SHORT_TREE))
    return dict(counts=stats,equivalent_on_bank=outputs,includes_any=cases,probe_rows=len(bank),
                exact_predicate_truth_vectors=vectors)
