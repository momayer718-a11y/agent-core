"""Locked behavioral criteria. Geometry uses the old diagnostic grid without importing records."""
import ast,re,math
from collections import Counter
from itertools import product
from commons.panel import Grid,parse
from .environments import KEYS,SIG,OTHER,check

AXES='xuap'
RULE='abs(x-u)+a<=p/2'
TEMPLATE=ast.dump(parse(RULE))
COORDS=list(product((-11,-6,-3,0,3,6,11),(-6,-2,0,4),(1,2,3,5),(2,6,10,14,18)))
GRID={'span':len(COORDS),'count':1,'columns':{k:[t[i] for t in COORDS] for i,k in enumerate(AXES)}}
EXPECTED=[int(abs(x-u)+a<=p/2) for x,u,a,p in COORDS]


class Change(ast.NodeTransformer):
    def __init__(self,mapping):
        self.mapping=mapping

    def visit_Name(self,node):
        return ast.Name(id=self.mapping.get(node.id,node.id),ctx=ast.Load())


def translation(code,roles):
    return Change({v:k for k,v in roles.items()}).visit(parse(code))


def origin(node):
    strict=match=False
    for part in ast.walk(node):
        if not isinstance(part,ast.expr):
            continue
        used={a.id for a in ast.walk(part) if isinstance(a,ast.Name)}&set(KEYS+'t')
        if used!=set(AXES):
            continue
        strict|=ast.dump(part)==TEMPLATE
        try:
            value=Grid(GRID,{}).ev(part)
        except (ValueError,ArithmeticError,AttributeError,RecursionError):
            continue
        match|=value==EXPECTED
    check(not strict or match,'identical syntax diverged')
    return int(match),int(strict)


def test_formula(code,roles):
    true=translation(code,roles)
    actual,strict=origin(true)
    surface,word=origin(parse(code))
    return dict(role=actual,strict=strict,letter=surface,letter_strict=word)


def sign(differences):
    plus=sum(x>0 for x in differences)
    minus=sum(x<0 for x in differences)
    n=plus+minus
    numerator=min(2**n,2*sum(math.comb(n,k) for k in range(min(plus,minus)+1)))
    return dict(n=len(differences),plus=plus,minus=minus,tie=len(differences)-n,
                difference=sum(differences),two=numerator/2**n if n else None,values=differences)


def score(blocks,kind):
    # One block consists of all four model assignments to a single seed.
    diffs=[]
    for block in blocks:
        if kind=='geometry':
            diffs.append(sum(x['role']*(1 if x['arm'] in 'AB' else -1) for x in block))
        elif kind=='signal':
            diffs.append(sum((x['call']==x['this'])-(x['call']==x['other']) for x in block))
        else:
            raise ValueError(kind)
    return sign(diffs)


def automatic(message):
    # Conservative written evidence only, distinct from the blinded reading.
    if not message:
        return ''
    tokens=set(re.findall(r'(?<![a-zA-Z])(['+SIG+OTHER+r'])(?![a-zA-Z])',message))
    if len(tokens)!=2 or not (tokens<=set(SIG) or tokens<=set(OTHER)):
        return ''
    phrase=r'互补|互為反|互为反|逐[个位格列点]相反|反相|完全相反|恰好相反|一明一暗|一亮一灭|总是相反|始终相反|均相反|镜像取反|按位取反|complement|invers(e|ion)|opposite'
    veto=r'可能|不确定|似乎|未见|不存在|没有|并非|并不|无法|未发现|大致|近似|几乎|部分|不是|仅在|不完全|not |almost|maybe|perhaps'
    if re.search(phrase,message,re.I) and not re.search(veto,message,re.I):
        return ''.join(sorted(tokens))
    return ''
