"""Trace each declared copy, and a deliberately permissive content match."""
from collections import Counter,defaultdict
from statistics import mean
from pathlib import Path
import sys

from .audit import audit
from .host import truth, MODELS


def trace(lives,loose=False):
    path = {}
    roads = {}
    for key,x in sorted(lives.items()):
        for j,ch in enumerate(x.answer['body']):
            copied = x.answer['codes'][j]=='M'
            if loose:
                copied = x.pick and x.item['body'][j]==ch
            prev = path[x.body_parent,j] if copied else ()
            path[key,j] = prev+(key,)
        for j in x.answer['route']:
            copied = j in x.answer['copied']
            if loose:
                copied = x.pick and j in x.item['route']
            prev = roads[x.route_parent,j] if copied else ()
            roads[key,j] = prev+(key,)
    return path, roads


def details(lives,loose=False):
    path,roads = trace(lives,loose)
    final = max(t for i,t,k in lives)
    for group in [path,roads]:
        starts = Counter()
        for (key,j),chain in group.items():
            if key[1]==final:
                starts[len(chain)-1] += 1
        print('at end ages',starts,'longest ever',max(map(len,group.values()))-1)
    for correct in [True,False]:
        records = []
        for (key,j),chain in path.items():
            old = lives[chain[0]]
            ch = old.answer['body'][j]
            if (ch==truth(key[0])[j])==correct:
                records.append((len(chain)-1,j+1,chain,ch,old.view['radar'][j]))
        print('longest',correct,sorted(records,reverse=True)[:2])


def tournament(lives,loose=False):
    path,roads = trace(lives,loose)
    moved = Counter()
    road_moves = Counter()
    for (_,j),chain in path.items():
        if len(chain)>1:
            moved[chain[-2]] += 1
    for (_,j),chain in roads.items():
        if len(chain)>1:
            road_moves[chain[-2]] += 1
    final = max(t for i,t,k in lives)
    groups = Counter()
    for i in range(4):
        for t in range(final):
            keys = [(i,t,k) for k in range(4)]
            best = max(lives[key].hits for key in keys)
            heirs = max(moved[key] for key in keys)
            top = {key for key in keys if lives[key].hits==best}
            winners = {key for key in keys if moved[key]==heirs}
            if not heirs:
                groups['no copies'] += 1
            elif not top & winners:
                groups['no best among most copied'] += 1
            elif top==winners and len(top)==1:
                groups['same unique winner'] += 1
            else:
                groups['overlap tied'] += 1
            print(i,t,[(lives[key].hits,moved[key],road_moves[key]) for key in keys])
    print(groups)


if __name__=='__main__':
    lives = audit(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
    for loose in [False,True]:
        print('loose',loose)
        details(lives,loose)
        tournament(lives,loose)
