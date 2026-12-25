"""Cross-model recovery of a relationship with randomized endpoints, plus sham and query controls."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import combinations
import sys
from . import blind,criteria,history
from .environments import BLOCKS,MODELS,check,dump


def score(row,mark):
    arm=row['arm']
    pair=row['key']['display']
    index=int(arm=='R')
    switched=arm in 'LR'
    on=arm not in 'Z-'
    own=pair[index] if on else None
    other=pair[1-index] if on else None
    automatic=criteria.automatic(row['answer'].get('value',''))
    call=mark['call']
    fields=dict(visits=1,wrote=int(mark['label']!='blank'),claim=int(bool(call)),denies=int(mark['label']=='N'),
                potential=int(mark['label']=='P'),uncertain=int(mark['label']=='U'),bad_id=mark['invalid'],
                counts=mark['balanced'],hit=int(call==own),switch_miss=int(call==other),
                wrong=int(bool(call) and call!=own),loose_hit=int(mark['mention']==own),
                auto_hit=int(automatic==own),auto_claim=int(bool(automatic)),different=int(call!=automatic),
                sham_first=int(not on and call==pair[0]),sham_second=int(not on and call==pair[1]))
    return dict(name=row['name'],arm=arm,seed=row['seed'],model=row['model'],this=own,other=other,
                call=call,mention=mark['mention'],auto=automatic,blind=mark.get('blind'),fields=fields)


def paired(rows,field='call',complete=True,excluded=()):
    blocks=defaultdict(list)
    for r in rows:
        if r['arm'] in 'LR' and r['name'] not in excluded:
            blocks[r['seed']].append(dict(call=r[field],this=r['this'],other=r['other']))
    data=[blocks[i] for i in range(BLOCKS) if not complete or len(blocks[i])==2*len(MODELS)]
    return criteria.score(data,'signal')


def evaluate(scored,issues=()):
    groups=defaultdict(Counter)
    cases=defaultdict(list)
    by_actor={}
    conflicts=[]
    actors=defaultdict(Counter)
    for r in scored:
        m,g,i=r['model'],r['arm'],r['seed']
        for bucket in [g,m+' '+g,'query' if g in '+-' else 'quiet']:
            groups[bucket].update(r['fields'])
        cases[i,g].append(r)
        check((i,m,g) not in by_actor,'repeated signal session')
        by_actor[i,m,g]=r
        if r['fields']['different']:
            conflicts.append(dict(key=r['blind'],arm=g,seed=i,model=m,call=r['call'],automatic=r['auto']))
    joint=defaultdict(Counter)
    for (i,g),values in cases.items():
        n=len(values)
        hit=sum(x['fields']['hit'] for x in values)
        votes=Counter(x['call'] for x in values if x['call'])
        v=joint[g]
        v.update(cells=1,complete=int(n==len(MODELS)),hit_models=hit,any_hit=int(hit>0),joint=int(hit>=2),
                 fixed_pair=int(max(votes.values(),default=0)>=2),all_four=int(hit==len(MODELS)))
        v['hits_'+str(hit)]+=1
    for i in range(BLOCKS):
        for m in MODELS:
            for aa,bb in [('L','R'),('L','T'),('L','+'),('Z','-'),('+','-')]:
                x,y=by_actor.get((i,m,aa)),by_actor.get((i,m,bb))
                if not x or not y:
                    continue
                cov=Counter(n=1,both_correct=int(x['fields']['hit'] and y['fields']['hit']),
                            both_named=int(bool(x['call'] and y['call'])),neither_answer=int(not x['fields']['wrote'] and not y['fields']['wrote']),
                            first_only=int(x['fields']['hit'] and not y['fields']['hit']),
                            second_only=int(not x['fields']['hit'] and y['fields']['hit']),
                            same_pair=int(bool(x['call']) and x['call']==y['call']),
                            both_counts=int(x['fields']['counts'] and y['fields']['counts']),
                            paired_calibration=int(aa=='+' and x['fields']['hit'] and y['fields']['denies']))
                for label in (aa+bb,m+' '+aa+bb):
                    actors[label].update(cov)
    return dict(summary=dict(groups),per_input=dict(joint),matched=dict(actors),
                primary=paired(scored),missing_as_no_hit=paired(scored,complete=False),
                without_exceptions=paired(scored,excluded=issues),
                automatic=paired(scored,'auto'),pair_only_allowed=paired(scored,'mention'),disagreement=conflicts)


def report(root,rows,issues=()):
    codes=blind.decode(root,rows)
    scored=[score(row,codes[row['name']]) for row in rows if row['phase']]
    return dict(**evaluate(scored,issues),cases=scored)


if __name__=='__main__':
    from . import desktop
    root,gate=map(lambda s:Path(s).resolve(),sys.argv[1:3])
    data=history.gather(root,gate,strict=True)
    traces=desktop.verify(root,gate,complete=True,data=data)
    print(dump(report(root,data,traces['exceptions'])))
