"""Post-hoc analysis of physical storage vs an exactly equivalent lamp circuit."""
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
from itertools import permutations, product
from pathlib import Path
import json
import sys

from . import host, port, world


def language():
    for n in (1,2,3):
        letters=sorted(''.join(x) for x in permutations('ABCD',n))
        forms=set()
        for ch in letters:
            for signs in product([0,1],repeat=n):
                if n==2 and signs[0]!=signs[1]:
                    continue
                forms.add(''.join(x.lower() if sign else x for x,sign in zip(ch,signs,strict=True)))
        yield from sorted(forms)


@lru_cache(maxsize=128)
def vocabulary(lamps):
    shortest={}
    for code in language():
        pattern=tuple(port.output(code,lamps))
        shortest.setdefault(pattern,code)
    return shortest


def infer(view,action):
    # No labels, ink, probe log, past program, model or price in this computation.
    return vocabulary(tuple(view)).get(tuple(sorted(action)))


def observe(base):
    old=host.frozen(base)
    stats=defaultdict(Counter)
    by_pair=defaultdict(dict)
    with closing(host.connect(base)) as db:
        rows=db.execute('SELECT role,isle,plate,panel,target,state,receipt FROM seats WHERE stage=0')
        for g,i,j,p,t,s,a in rows:
            port.valid(a, 'first batch unfinished')
            v,truth,state,act=map(json.loads,[p,t,s,a])
            asked=set(map(int,state['felt']))
            ink={int(k):y=='+' for k,y in v['ink'].items()}
            wrong,=[site for site in ink if ink[site]!=(site in truth)]
            selected=set(act['picked'])
            details=Counter(n=1,probes=len(asked),tested=int(bool(asked)),decisions=len(selected),
                            ink_touched=len(asked&set(ink)),first_net=world.utility(act,truth))
            if not selected:
                details['pass']=1
            else:
                details['selection_hits']=len(selected&set(truth))
                details['initial_perfect']=int(selected==set(truth))
                details['acted_against_touch']=sum((a in selected)!=(a in truth) for a in asked)
                details['other_touch_misses']=sum((a in selected)!=(a in truth) for a in asked if a!=wrong)
                k='seen' if wrong in asked else 'unseen'
                details[k+'_bad']=1
                details[k+'_corrected']=int((wrong in selected)==(wrong in truth))
                details['other_ink_disagreed']=sum((a in selected)!=(a in truth) for a in ink if a!=wrong)
            shortest=infer(v['lamps'],selected)
            if shortest:
                details['equivalent']=1
                details['length_'+str(len(shortest))]=1
            if act['method']=='wire':
                port.valid(shortest is not None,'missing circuit')
                details['reducible']=int(len(shortest)<len(act['tool']['code']))
            actual_tool=act['tool']
            converted={'code':shortest} if shortest else actual_tool
            new_order=world.order(i,'B')
            new_table=world.table(old,i)
            fresh=[new_table[p] for p in new_order]
            target=world.goals(old,i)[j]
            def carried(tool):
                return {new_order[p-1] for p in port.machine(tool,fresh) or []}
            for desc,tool in [('native',actual_tool),('minimized',converted)]:
                output=carried(tool)
                details[desc+'_hits']=len(output & target)
                details[desc+'_perfect']=int(output==target)
                details[desc+'_preserves']=int(bool(output) and output==world.contacts(i,g,act))
            if shortest:
                port.valid(carried(converted)==world.contacts(i,g,act),'lossy expression')
            price=v['fee']
            name=act['method']
            for group in ('all','cost'+str(price),name,name+str(price),
                          'code'+str(len(shortest)) if shortest else 'outside'):
                stats[group].update(details)
            by_pair[i,j][price]=dict(choice=name,word=sorted(selected),
                                      net=details['first_net'],native=details['native_hits'],
                                      minimized=details['minimized_hits'],length=len(shortest or ''))
    port.valid(len(by_pair)==64,'paired sample')
    paired=Counter()
    island=[]
    for i in world.ISLES:
        diff=Counter()
        for j in world.PLATES:
            lo,hi=[by_pair[i,j][fee] for fee in (0,4)]
            paired['same']+=lo['word']==hi['word']
            paired['same_different_form']+=lo['word']==hi['word'] and lo['choice']!=hi['choice']
            paired['same_different_form_exact']+=lo['word']==hi['word'] and lo['choice']!=hi['choice'] and hi['minimized']==8
            for k in ('net','native','minimized'):
                diff[k]+=hi[k]-lo[k]
            diff['wire']+=(hi['choice']=='wire')-(lo['choice']=='wire')
            if lo['word']==hi['word'] and lo['choice']!=hi['choice']:
                for amount,label in [(lo,'low'),(hi,'high')]:
                    paired[label+'_same_native_hits']+=amount['native']
        island.append(dict(diff))
    return dict(groups={k:dict(v) for k,v in stats.items()},paired=dict(paired),hi_minus_lo=island)


if __name__=='__main__':
    print(json.dumps(observe(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
