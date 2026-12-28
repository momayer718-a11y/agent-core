"""Chosen from the marginal histograms only. No transition counts here."""
import json
from pathlib import Path
import random

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'beyond.json'
VERSION='pairing-v1'
GROUPS=tuple(range(1,11))
ARMS=('A','B','X','Y')
MODES=('F','C')
NAMES='ABCDEFGHJKLMNPQRSTUVWXYZ'
MODELS=('gpt-6.3-astra','gpt-6.2-astra','gpt-6.2-sol','gpt-6.1-terra','gpt-6.1-sol')
EXAMPLE=(5,18,21,'01.23.24.34.56.57.67')


def shuffle(label,seq):
    x=list(seq)
    random.Random(VERSION+':'+label).shuffle(x)
    return x


def cases():
    groups=json.loads(SOURCE.read_text())
    lookup={(z['block'],u['i'],u['j'],u['code']):u for z in groups for u in z['identical']}
    assert len(lookup)==50
    chosen=[EXAMPLE]*5
    for k in sorted({key[3] for key in lookup}):
        rest=sorted(q for q in lookup if q[3]==k and not(q[0]==5 and {q[1],q[2]}&{18,21}))
        assert rest
        chosen.append(shuffle('test:'+k,rest)[0])
    assert len(chosen)==10
    return {b:(q,lookup[q]) for b,q in enumerate(chosen,1)}


def model(b):
    return MODELS[(b-1)%5]


def order():
    return shuffle('seats',[(b,m,a) for b in GROUPS for m in MODES for a in ARMS])


def print_draw():
    return dict(version=VERSION,swap=[2,5],cases={str(b):[list(q),model(b),len(v['hist'])]
                                               for b,(q,v) in cases().items()},order=order())


if __name__=='__main__':
    print(json.dumps(print_draw(),ensure_ascii=False,separators=(',',':'),sort_keys=True))
