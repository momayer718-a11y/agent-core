"""Account for display visibility of inherited errors and all explicit links."""
from collections import Counter
from pathlib import Path
import sys

from .audit import audit
from .host import truth,MODELS
from .lineage import trace


def report(lives):
    paths,_ = trace(lives)
    links = Counter()
    for x in lives.values():
        if not x.pick:
            continue
        i,t,k = x.key
        for j,c in enumerate(x.answer['codes']):
            if c!='M':
                continue
            correct = x.answer['body'][j]==truth(i)[j]
            visible = (j+1) in x.item['route']
            same = x.body_parent[2]==k
            links[correct,visible,same] += 1
    print('correct, preview, same model',dict(links))
    for (key,j),path in paths.items():
        if j!=5 or path[0]!=(0,0,3):
            continue
        x = lives[key]
        print('star6',key,MODELS[key[2]],'truth',truth(0)[j],'radar',x.view['radar'][j],
              'shown?',x.item is not None and j+1 in x.item['route'],
              'choice',x.answer['codes'][j],x.answer['body'][j],x.arm,'M count',x.answer['codes'].count('M'))
    for x in lives.values():
        if x.key[:2] == (0,4):
            print('star6 after chain', x.key, x.view['radar'][5],
                  [a['body'][5] for a in x.view['items'] if 6 in a['route']],
                  x.item['body'][5] if x.pick else None, x.body_parent, x.answer['codes'][5])
        if x.arm=='graft' and x.answer['codes'].count('M')==24 and len(x.answer['copied'])==6:
            print('dual source',x.key,x.body_parent,lives[x.body_parent].hits,
                  x.route_parent,lives[x.route_parent].hits,x.answer['copied'])
    for z in [False,True]:
        chains = [(len(p)-1,p,j+1) for (key,j),p in paths.items()
                  if (lives[key].answer['body'][j]==truth(key[0])[j])==z]
        print('longest',z,max(chains))


if __name__=='__main__':
    report(audit(Path(sys.argv[1]).resolve(),int(sys.argv[2])))
