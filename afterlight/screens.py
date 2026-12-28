"""Identify a widening of choices from visible peaks and one paired action only.
No imports from any apparatus. The moderator only supplies groups and directed pairs.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import re
import sys


def require(value,msg):
    if not value:
        raise ValueError(msg)


@dataclass(frozen=True)
class Sky:
    peaks:frozenset
    yield_:int

    @property
    def shape(self):
        return (len(self.peaks),self.yield_)


def read_screen(body):
    # Ignore the heading, words of the action, previews, metadata and all notes.
    front=body.split('```text\n')[1].split('\n```')[0]
    return Sky(frozenset(map(int,re.search(r'in sight order: ([0-9, ]+)\.',front)[1].split(', '))),
               int(re.search(r'The most you can gather is (\d+)\.',front)[1]))


def read_action(body):
    q=re.findall(r'^\| 落定 \| [^|]+ \| (\d+|—) \| (\d+) \|$',body,re.M)
    require(len(q)==1,'landing')
    return (None if q[0][0]=='—' else int(q[0][0]),int(q[0][1]))


def recover(skies):
    # No input names, no thresholds for counts, yield, or position.
    options=list(skies)
    union=frozenset().union(*(x.peaks for x in options))
    wide=[x for x in options if x.peaks==union]
    require(len(wide)==1,'no unique cover')
    reference=[x for x in options if x.yield_==wide[0].yield_ and x.peaks<union]
    require(len(reference)==1,'ambiguous baseline')
    return wide[0],reference[0]


def classify(signature,sky,action,child):
    wide,old=signature
    t,value=action
    seen=sky==wide
    used=seen and t in wide.peaks-old.peaks and value==wide.yield_
    widened=child.shape==wide.shape
    return dict(received=seen,used=used,child=widened,complete=used and widened)


def identify(cases,panels):
    # Both the cases and panels are stripped of all strings naming arms, actors and conditions.
    known=recover(panels)
    return [classify(known,*case) for case in cases]


def replay(a):
    root=Path(__file__).parent/('first' if a==1 else 'second')
    output={}
    second=4*a-2
    for b in range(18*a-17,18*a+1):
        def read(g,t):
            return (root/f'{g:02}-{b:02}-{t}.md').read_text()
        panels=[read_screen(read(second+2,t)) for t in 'ABCDEFG']
        items=[]
        for k in 'KDSB':
            body=read(second,k)
            items.append((read_screen(body),read_action(body),read_screen(read(second+1,k))))
        raw=identify(items,panels)
        require(raw==identify(items,reversed(panels)),'order leak')
        for k,v in zip('KDSB',raw,strict=True):
            output[f'{second:02}-{b:02}-{k}']=v
    return output


def summary(rows):
    groups={k:[v for key,v in rows.items() if key.endswith(k)] for k in 'KDSB'}
    return {k:dict(n=len(items),**{j:sum(v[j] for v in items) for j in
            ('received','used','child','complete')}) for k,items in groups.items()}


if __name__=='__main__':
    v=replay(1)
    if '--first' not in sys.argv:
        v.update(replay(2))
    print(json.dumps(summary(v),sort_keys=True))
