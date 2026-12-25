"""Opportunity-controlled retention and descriptive within-chart comparison."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
from statistics import mean

from .audit import audit
from .host import truth
from .lineage import trace


def chart_samples(lives,loose):
    for x in lives.values():
        if not x.pick:
            continue
        sky = truth(x.key[0])
        rows = []
        for j,ch in enumerate(x.item['body']):
            if ch=='?':
                continue
            radar = x.view['radar'][j]
            used = x.answer['body'][j]==ch if loose else x.answer['codes'][j]=='M'
            rows.append((ch==sky[j],used,'blind' if radar=='?' else 'support' if radar==ch else 'conflict'))
        yield x,rows


def selection(lives,loose=False):
    for condition in ('all','blind','support','conflict'):
        deltas = []
        for x,rows in chart_samples(lives,loose):
            pos = [use for ok,use,z in rows if ok and condition in ('all',z)]
            neg = [use for ok,use,z in rows if not ok and condition in ('all',z)]
            if pos and neg:
                deltas.append(mean(pos)-mean(neg))
        print(condition,'eligible paired charts',len(deltas),'delta',round(mean(deltas),4) if deltas else None,
              'signs',Counter((x>0)-(x<0) for x in deltas))
    total = Counter()
    atom,roads = trace(lives,loose)
    for (key,j),chain in atom.items():
        if len(chain)>1:
            x = lives[chain[0]]
            total['first guess' if x.view['radar'][j]=='?' else 'first visible',
                  x.answer['body'][j]==truth(key[0])[j]] += 1
    print('transfer events by source and correctness',total)


if __name__=='__main__':
    data = audit(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
    for loose in [False,True]:
        print('loose',loose)
        selection(data,loose)
