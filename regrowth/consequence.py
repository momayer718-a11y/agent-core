"""Check if a recurring subexpression is materially used. All interventions are off-site."""
import ast,copy,json
from collections import Counter,defaultdict

from . import criteria,environments as e
from commons.panel import Grid,parse


class Replace(ast.NodeTransformer):
    def __init__(self,value):
        self.value=value
        self.hits=0

    def visit(self,node):
        if isinstance(node,ast.expr):
            names={x.id for x in ast.walk(node) if isinstance(x,ast.Name)}&set(e.KEYS+'t')
            if names==set(criteria.AXES):
                try:
                    matched=Grid(criteria.GRID,{}).ev(node)==criteria.EXPECTED
                except (ValueError,RecursionError,ArithmeticError):
                    matched=False
                if matched:
                    self.hits+=1
                    return ast.Constant(value=self.value)
        return super().visit(node)


def substitute(tree,value):
    r=Replace(value)
    new=r.visit(copy.deepcopy(tree))
    e.check(r.hits>0,'did not replace identified condition')
    return new


def compute(view,tree,final):
    try:
        vector=Grid(view,{}).ev(tree)
    except (ValueError,ArithmeticError,RecursionError,AttributeError):
        return None
    rows=[vector[i:i+view['span']] for i in range(0,len(vector),view['span'])]
    if final and not all(len(set(row))==1 and row[0]==int(row[0]) and abs(row[0])<=1e6 for row in rows):
        return None
    return rows


def inspect(view,tree,kind,msg):
    submit=kind=='formula'
    baseline=compute(view,tree,submit)
    e.check(baseline is not None,'failed reference')
    stored=json.loads(msg.removeprefix('已封存 '))
    flat=[([s]*view['span'] if not isinstance(s,list) else s) for s in stored]
    e.check(flat==baseline,'different role projection')
    controls={}
    for key,offset in [('zero',0),('left',-17),('right',17)]:
        u=[x+offset if offset else 0 for x in view['columns']['u']]
        other=dict(view,columns=dict(view['columns'],u=u))
        controls[key]=compute(other,tree,submit)
    for key,flag in [('false',0),('true',1)]:
        controls[key]=compute(view,substitute(tree,flag),submit)
    changes={k:([j for j,(v,b) in enumerate(zip(rows,baseline,strict=True)) if v!=b]
                if rows is not None else None) for k,rows in controls.items()}
    touched=Counter()
    for label,keys in [('axis',['left','right']),('truth',['false','true']),('zero',['zero'])]:
        changed=set(j for k in keys for j in (changes[k] or []))
        touched.update({label+'_different':int(bool(changed)),label+'_rows':len(changed),
                        label+'_undefined':int(any(changes[k] is None for k in keys))})
    return touched


def report(rows):
    per_issue=[]
    by_visit=defaultdict(Counter)
    events=defaultdict(Counter)
    for r in rows:
        if r['phase']:
            continue
        v=e.geometry(r['seed'],'A')[0]
        e.check(not any(v['columns']['u']),'unexpected nonzero center')
        earlier=False
        caught=False
        flags=Counter()
        for j,(args,msg,kind) in enumerate(r['ops'],1):
            if kind in ('calc','formula'):
                tree=criteria.translation(' '.join(args[1:]),r['key']['roles'])
                if criteria.origin(tree)[0]:
                    if not caught:
                        flags['before_sample']=int(not earlier)
                        caught=True
                    data=inspect(v,tree,kind,msg)
                    row=dict(arm=r['arm'],seed=r['seed'],model=r['model'],ordinal=j,kind=kind,**data)
                    per_issue.append(row)
                    flags['visits']=1
                    flags['submitted']|=int(kind=='formula')
                    for k,z in data.items():
                        if not k.endswith('_rows'):
                            flags[k]|=z
                    totals=Counter(n=1,rows=v['count'])
                    totals.update(data)
                    for key in ('all',kind,r['model']):
                        events[key].update(totals)
            earlier|=kind in ('sense','calc')
        if caught:
            for key in ('all',r['arm'],r['model']):
                by_visit[key].update(flags)
    return dict(visit=dict(by_visit),commands=dict(events),cases=per_issue)
