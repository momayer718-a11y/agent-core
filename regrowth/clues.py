"""Exploratory checks on volunteered letters and disagreement with the mechanical screen."""
from collections import Counter
from .environments import check,SIG,OTHER


def report(rows,scored):
    coded={c['name']:c for c in scored}
    calls=Counter()
    models=Counter()
    tests=Counter()
    conflict=Counter()
    temporal=[]
    for r in rows:
        if not r['phase']:
            continue
        a=r['arm']
        word=r['answer'].get('value','')
        letter=word.upper()
        c=coded[r['name']]
        if r['phase']==1 and len(letter)==1 and letter in SIG+OTHER:
            calls[letter]+=1
            models[r['model']]+=1
            tests[a]+=1
            if a in 'LR':
                in_current=letter in c['this']
                in_moved=letter in c['other']
                tests.update(changed=1,current=int(in_current),other=int(in_moved),
                             neither=int(not (in_current or in_moved)))
        if c['fields']['different']:
            conflict.update(n=1,positive_question=int(a=='+'),has_phrase=int('相反' in word),
                            named_correct=int(c['call']==c['this'] and not c['auto']))
        if '前后两段记录每一格都相反' in word and a=='+':
            # A single channel's timewise complement is outside the two-channel score.
            lines=r['ops'][0][1].splitlines()[2:-1]
            selected=[(t,u) for k,t,u in map(str.split,lines) if k in word]
            if len(selected)==1:
                x,y=selected[0]
                temporal.append(dict(different=sum(i!=j for i,j in zip(x,y,strict=True)),n=len(x)))
    check(tests['changed']==tests['current']+tests['other']+tests['neither'],'inconsistent roles')
    return dict(single=calls,models=models,positions=tests,automatic_difference=conflict,
                within_channel=temporal)
