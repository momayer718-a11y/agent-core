"""What a single tactile observation can recover from an ideal, directly addressable pattern."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import json
import sys

from . import host, world
from .counterfactual import WORDS
from .loops import bits
from .port import valid
from .trace import FULL


def observe(word,truth):
    h=(word&truth).bit_count()
    raw=6*h-24
    sensed=[]
    for q in world.SITES:
        bit=1<<q
        same=bool(word&bit)==bool(truth&bit)
        chosen=word if same else FULL^word
        sensed.append(6*(chosen&truth).bit_count()-25)
    expected=Fraction(sum(sensed),16)
    valid(expected==Fraction(3,2)*(h-4)**2-1,'one probe')
    return dict(hits=h,direct=raw,sensed=expected,perfect=int(h==8),
                inverse=int(h==0),orthogonal=int(h==4))


def report(base):
    history=host.frozen(base)
    random=sum(observe(w,255)['sensed'] for w in WORDS)/len(WORDS)
    valid(random==Fraction(3,5),'uniform over balanced words')
    rows={}
    for name in ('T','F','M','good','other','Mf','Ms','complement'):
        by_target=[Counter() for j in world.PLATES]
        for i in world.ISLES:
            w=FULL^bits(history[i]['good']) if name=='complement' else bits(history[i][name])
            parts=[observe(w,bits(target)) for target in world.goals(history,i)]
            valid(sum(x['sensed'] for x in parts)<=20,'four orthogonal directions')
            for rec,outcome in zip(by_target,parts,strict=True):
                rec.update(outcome)
        rows[name]=dict(axes=[{k:float(v) for k,v in rec.items()} for rec in by_target],
                        per_attempt=sum(float(rec['sensed']) for rec in by_target)/64)
    return dict(uniform=float(random),sources=rows)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
