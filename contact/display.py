"""Only anonymous activation counts and scores, never a site-level action or model identifier."""
import json
from pathlib import Path
import sys

from . import metrics, world
from .port import valid


def summarize(old, data, records, source, threshold):
    awake=[0]*4
    again=[0]*4
    n=m=score=plain=null4=0
    errors=seen_b=seen_c=linked=linked_true=both=0
    for i in world.ISLES:
        a=world.marks(data,i,'A')
        d=world.marks(data,i,'D')
        pulse=set(old[i][source])
        first=world.touch(pulse,a,threshold)
        wrong=pulse-set(old[i]['good'])
        errors+=len(wrong)
        all_b=set()
        all_c=set()
        paths=set()
        second=set()
        n+=int(bool(first))
        null4+=len(first)*sum(records['B',i,j]['score'] for j in world.PLATES)
        for j in first:
            awake[j]+=1
            score+=records['B',i,j]['score']
            plain+=records['B',i,j]['direct']
            word=world.contacts(i,'B',data['B',i,j])
            all_b.update(word)
            listeners=world.touch(word,d,threshold)
            second.update(listeners)
            for k in listeners:
                destination=world.contacts(i,'C',data['C',i,k])
                all_c.update(destination)
                paths.update(word&destination)
        seen_b+=len(wrong&all_b)
        seen_c+=len(wrong&all_c)
        both+=len(wrong&all_b&all_c)
        linked+=len(wrong&paths)
        linked_true+=len((pulse-wrong)&paths)
        m+=int(bool(second))
        for j in second:
            again[j]+=1
    valid(0<=linked<=both<=min(seen_c,seen_b)<=max(seen_c,seen_b)<=errors,'path count')
    valid(linked_true<=128-errors,'true count')
    return dict(first=awake,second=again,active=n,continued=m,score=score,random=null4/4,tool=plain,
                errors=errors,seenB=seen_b,seenC=seen_c,both=both,linked=linked,linkedTrue=linked_true)


def display(base):
    h,d,r=metrics.load_run(base)
    table={source:[summarize(h,d,r,source,t) for t in range(1,9)] for source in ('M','T','F','good','Mf','Ms')}
    for source,values in table.items():
        for t,summary in enumerate(values,1):
            primary=metrics.routed(h,d,r,'B',source,t)
            valid(primary['selected_details']['score']==summary['score'],'figure score')
            valid(primary['expected']==summary['random'],'figure baseline')
            valid(primary['selected_details']['n']==sum(summary['first']),'figure count')
            valid(primary['selected_details']['direct']==summary['tool'],'figure tool')
            valid(summary['continued']<=summary['active']<=16,'island count')
    trial=table['M'][5]
    valid(sum(trial['second'])==sum(1 for x in r.values() if x['phase']==2),'recorded second count')
    return table


if __name__=='__main__':
    print(json.dumps(display(Path(sys.argv[1]).resolve()),separators=(',',':')))
