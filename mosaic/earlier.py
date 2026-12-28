"""Read only. Count all previous four-model chains, and the tails of paired relays."""
from pathlib import Path
from collections import Counter
import sys

from shoal import audit, host, relay, lineage


def review(base):
    lives=audit.audit(base)
    paths,_=lineage.trace(lives)
    triads=Counter()
    opportunities=Counter()
    for (key,j),path in paths.items():
        ok=lives[key].answer['body'][j]==host.truth(key[0])[j]
        if len({p[2] for p in path})==4:
            print('visited all four',path,j+1,ok)
        if len(path)>1 and key[2]!=path[-2][2]:
            triads[ok]+=1
    # Count each parent position once, even if two children saw it.
    offers={}
    for y in lives.values():
        if not y.pick or y.key[2]==y.body_parent[2]:
            continue
        for j,ch in enumerate(y.item['body']):
            if ch=='?':
                continue
            seen=offers.setdefault((y.body_parent,j),[ch==host.truth(y.key[0])[j],False,False])
            seen[1] |= y.answer['codes'][j]=='M'
            seen[2] |= y.answer['body'][j]==ch
    for ok,strict,loose in offers.values():
        opportunities[ok,'all']+=1
        opportunities[ok,'declared']+=strict
        opportunities[ok,'same content']+=loose
    print('explicit transfers across models',triads,'unique positions',opportunities)
    p=relay.sources(base,lives)
    c=relay.outcomes(base,p)
    for blind in [True,False]:
        counts=Counter()
        for (i,k,t),(sites,x) in p.items():
            if not t:
                continue
            _,y=p[i,k,0]
            v,u=c[i,k,1]
            _,z=c[i,k,0]
            for j in sites:
                if (v['radar'][j]=='?')!=blind:
                    continue
                right=host.truth(i)[j]
                if x['body'][j]==right and y['body'][j]!=right:
                    counts[u['body'][j]==right,z['body'][j]!=right]+=1
        print('blind?',blind,'right branch retained, wrong branch retained',counts)


if __name__=='__main__':
    review(Path(sys.argv[1]).resolve())
