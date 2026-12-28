"""Test whether a visible note reappears as a position selector, with off-site interventions."""
import ast
from collections import Counter,defaultdict
import copy
import json
from pathlib import Path
import sys

from . import copies,material,observe
from .panel import CELLS,REDUCE,Grid,parse,require

POSITIONS=dict(span=16,count=1,columns={'t':list(range(1,17))})


def parts(node):
    names={x.id for x in ast.walk(node) if isinstance(x,ast.Name)}-CELLS.keys()-REDUCE.keys()
    if names=={'t'}:
        value=Grid(POSITIONS,{}).ev(node)
        if set(value)=={0,1} and sum(value)>=7:
            yield node,frozenset(i+1 for i,bit in enumerate(value) if bit)
        return
    if 't' in names:
        for child in ast.iter_child_nodes(node):
            if isinstance(child,ast.expr):
                yield from parts(child)


def candidates(notes,full):
    out={}
    for name,entry in notes.items():
        source=frozenset(int(n) for n in entry[1].split() if n!='?')
        if name=='m1':
            require(len(full)==8 and len(source)==7 and source<full,'wrong missing position')
            out[name]=(source,full)
        else:
            out[name]=(source,source)
    return out


def compare(options,names,pos):
    indicators=Counter()
    for name in names:
        shown,expected=options[name]
        if name=='m1':
            if shown==pos:
                indicators['seven']=1
            if len(pos)==8 and shown<pos:
                indicators['filled']=1
                if pos==expected:
                    indicators['recovered']=1
                else:
                    indicators['different_fill']=1
        elif pos==shown:
            indicators['complete' if name=='m0' else 'spliced']=1
        if pos==expected:
            indicators['exact']=1
    if indicators:
        indicators['any']=1
    return indicators


class Change(ast.NodeTransformer):
    def __init__(self,needle,flip):
        self.needle=needle
        self.flip=flip
        self.hits=0

    def visit(self,node):
        if node is self.needle:
            self.hits+=1
            return ast.UnaryOp(op=ast.Not(),operand=node) if self.flip else ast.Constant(value=0)
        return super().visit(node)


def perturb(root,piece,view,items):
    def recalc(tree):
        try:
            return Grid(view,items).ev(tree)
        except (ArithmeticError,ValueError):
            return None
    baseline=recalc(root)
    require(baseline is not None,'cannot reproduce selector')
    alternatives=[]
    for flip in (False,True):
        tree,child=copy.deepcopy((root,piece))
        patch=Change(child,flip)
        out=recalc(patch.visit(tree))
        require(patch.hits==1,'selector missing')
        alternatives.append(out)
    return dict(changed=int(any(out is not None and out!=baseline for out in alternatives)),
                removed=int(alternatives[0] is not None and alternatives[0]!=baseline),
                complement=int(alternatives[1] is not None and alternatives[1]!=baseline),
                undefined=int(None in alternatives))


def measure(data,old):
    initial=[]
    for i,room in enumerate(data['book']):
        src=old[material.rng('old',i).randrange(len(old))]
        full=frozenset(k+1 for k in src['M'])
        initial.append(candidates(room['start'],full))
    groups=defaultdict(Counter)
    separate=defaultdict(Counter)
    cases=[]
    for (i,t,g),v in data['visits'].items():
        if v['kind']!='L':
            continue
        visits=Counter(n=1)
        per_table=[Counter() for _ in initial]
        opened=set()
        events=[]
        for a in v['details']:
            opened.update(s[-1] for s in a['read'] if s[1]<0)
            code=copies.typed(a)
            if not code:
                continue
            tree=parse(code)
            for branch,pos in parts(tree):
                visits['has_mask']=1
                if not opened:
                    visits['before_read']=1
                    continue
                visits['mask_after_read']=1
                for j,options in enumerate(initial):
                    facts=compare(options,opened,pos)
                    if not facts:
                        continue
                    per_table[j]|=facts
                    if j!=i:
                        continue
                    changes=perturb(tree,branch,a['view'],a['entry'])
                    facts.update(changes)
                    if a['action']=='end':
                        facts['in_submission']=1
                        facts['changed_submission']=changes['changed']
                    per_table[j]|=facts
                    events.append(dict(order=a['ord'],op=a['action'],size=len(pos),facts=facts))
        visits['read']=int(bool(opened))
        visits.update(per_table[i])
        visits['other_any']=sum(x['any'] for j,x in enumerate(per_table) if j!=i)
        visits['other_exact']=sum(x['exact'] for j,x in enumerate(per_table) if j!=i)
        visits['other_possible']=(len(initial)-1)*visits['mask_after_read']
        stage='discovery' if t<=4 else 'later'
        for label in (stage,stage+(' job' if v['view']['request'] else ' blank'),v['group'],'all'):
            groups[label].update(visits)
        for step in range(len(initial)):
            other=per_table[(i+step)%len(initial)]
            separate[stage+' '+str(step)].update(any=other['any'],exact=other['exact'])
        if events:
            cases.append(dict(room=i+1,time=t+1,line=g,model=v['model'],events=events))
    return dict(groups=dict(groups),shift=dict(separate),cases=cases)


if __name__=='__main__':
    print(json.dumps(measure(observe.gather(Path(sys.argv[1]).resolve()),
                             json.loads(Path(sys.argv[2]).read_text())),indent=2,sort_keys=True))
