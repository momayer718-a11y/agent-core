"""Describe attraction, adoption, and longer-term retention separately."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from statistics import mean

from .audit import audit
from .host import ARMS, MODELS, make, truth


def stats(rows):
    return [len(rows), *(round(mean(a),3) for a in zip(*[
        (x.hits,x.fuel,x.points,x.answer['codes'].count('M'),len(x.answer['copied'])) for x in rows]))]


def attraction(x,lives):
    i,t,k = x.key
    parents = [lives[i,t-1,j] for j in range(4)]
    _,sources = make(i,t,k,[p.answer for p in parents])
    cols = []
    for item,(a,b) in zip(x.view['items'],sources):
        body,road = item['body'],item['route']
        show = [body[j-1] for j in road]
        radar = [x.view['radar'][j-1] for j in road]
        agree = sum((1 if v==r else -1) for v,r in zip(show,radar) if '?' not in (v,r))
        target = show.count(x.view['want'])
        correct = sum(truth(i)[j-1]==x.view['want'] for j in road)
        cols.append((parents[a].hits,target,agree,correct,parents[a].points))
    return list(zip(*cols))


def choices(rows,lives):
    chosen = [x for x in rows if x.pick]
    if not chosen:
        return
    all_cols = [attraction(x,lives) for x in chosen]
    print('opened',len(chosen),'position',Counter(x.pick for x in chosen))
    for j,name in enumerate(['true_hits','preview_want','radar_agreement','route_true_fuel','parent_points']):
        values = [cols[j] for cols in all_cols]
        observed = [v[x.pick-1] for v,x in zip(values,chosen)]
        win = sum((m==max(v))/v.count(max(v)) for m,v in zip(observed,values))
        print(name,'opened vs offered',round(mean(observed),4),
              round(mean(map(mean,values)),4),'shared best',round(win,3))


def transmission(rows):
    freq = defaultdict(Counter)
    for x in rows:
        if not x.pick:
            continue
        sky = truth(x.key[0])
        for j,old in enumerate(x.item['body']):
            if old=='?':
                continue
            ray = x.view['radar'][j]
            desc = 'blind' if ray=='?' else 'support' if old==ray else 'disagree'
            for cat in ['all',desc,x.arm]:
                counts = freq[cat,old==sky[j]]
                counts['available'] += 1
                counts['explicit'] += x.answer['codes'][j]=='M'
                counts['match'] += x.answer['body'][j]==old
        for j in x.item['route']:
            counts = freq['route',sky[j-1]==x.view['want']]
            counts['available'] += 1
            counts['explicit'] += j in x.answer['copied']
            counts['match'] += j in x.roads
    for key,c in sorted(freq.items()):
        print(*key,c['available'],c['explicit'],c['match'],
              round(c['explicit']/c['available'],4),round(c['match']/c['available'],4))


def generations(lives,t):
    copies,roads = Counter(),Counter()
    for x in lives.values():
        if x.key[1]!=t:
            continue
        for j,org in enumerate(x.origins):
            copies[org,j] += 1
        for j,org in x.roads.items():
            roads[org,j] += 1
    print('tide',t,'age, unique bits, correct bits, copies, unique route markers')
    for h in range(t+1):
        born = t-h
        group = [(o,j) for o,j in copies if o[1]==born]
        print(h,len(group),sum(lives[o].answer['body'][j]==truth(o[0])[j] for o,j in group),
              sum(copies[g] for g in group),sum(o[1]==born for o,j in roads))


def report(lives):
    rounds = 1+max(key[1] for key in lives)
    rows = [v for v in lives.values() if v.key[1]>0]
    print('n, hits, fuel, score, M, m')
    for arm in ARMS:
        subset = [v for v in rows if v.arm==arm]
        print(arm,stats(subset))
        print('arm',arm,'score by island',
              [mean(v.points for v in subset if v.key[0]==i) for i in range(4)])
        print('arm',arm,'score excluding each island',
              [round(mean(v.points for v in subset if v.key[0]!=i),3) for i in range(4)])
        choices(subset,lives)
    for j,model in enumerate(MODELS):
        subset = [v for v in rows if v.key[2]==j]
        print(model,stats(subset))
    choices(rows,lives)
    transmission(rows)
    for t in range(rounds):
        generations(lives,t)


if __name__=='__main__':
    report(audit(Path(sys.argv[1]).resolve(),int(sys.argv[2])))
