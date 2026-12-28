"""Rebuild the complete set of summaries and check the private reference copies."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import sys

from . import (consume, desktop, display, independent, localnull, orientation, reflex, repair,
               review, sensitivity, shortcut, stability, trace)
from .port import valid


def independent_history(root):
    """Use separately decoded commands, actual recorded edges, and no fixture tables."""
    rows,fires,_=independent.read(root)
    old=json.loads((root/'memory.json').read_text())
    totals=Counter()
    cases=[]
    for i in range(16):
        start=set(old[i]['M'])
        aim=set(old[i]['good'])
        wrong=start-aim
        forward=set()
        next_wave=set()
        carried=set()
        selected={k for k in range(4) if rows['B',i,k]['stage']==1}
        active={k for k in range(4) if rows['C',i,k]['stage']==2}
        for k in selected:
            forward.update(rows['B',i,k]['trace'])
        for k in active:
            next_wave.update(rows['C',i,k]['trace'])
        edges=[]
        for f in fires:
            if f['wave']!=2 or f['isle']!=i or not f['hot']:
                continue
            a,b=f['source'],f['plate']
            valid(a in selected and b in active,'endpoints')
            left=rows['B',i,a]
            right=rows['C',i,b]
            path=left['trace']&right['trace']
            carried.update(path)
            edges.append(dict(first=a+1,second=b+1,
                old_errors_first=len(left['trace']&wrong),old_errors_second=len(right['trace']&wrong),
                old_errors_both=len(path&wrong),same_correct=len(path&start&aim),
                first_score=left['score'],second_score=right['score']))
        valid({e['second']-1 for e in edges}==active,'missing contact')
        counts=dict(errors=len(wrong),seenB=len(forward&wrong),seenC=len(next_wave&wrong),
                    linked=len(carried&wrong),both=len(wrong&forward&next_wave),
                    linkedTrue=len(carried&aim&start))
        totals.update(counts)
        cases.append(dict(island=i+1,counts=counts,paths=edges))
    return dict(totals=dict(totals),cases=cases)


def compare(main,tables,trials,senses,damage,checks,history,devices,changed,ideal):
    core=main['study']
    b,c=core['primary'],core['second']
    recorded=tables['M'][5]
    for k,v in history['totals'].items():
        valid(v==recorded[k],'raw edge count')
    for label,item in trials['sources'].items():
        direct=item['comparisons']['observed']
        panel=tables[label][5]
        for old,key in [('b_error','seenB'),('c_error','seenC'),('path_error','linked'),
                        ('path_true','linkedTrue'),('wrong','errors'),('net','score')]:
            valid(direct[old]==panel[key],'independent trace totals')
        valid(direct['b_count']==sum(panel['first']) and direct['c_count']==sum(panel['second']),
              'switch population')
        target=ideal['sources'][label]['axes'][0]
        valid(direct['correct']==target['hits'],'opposite orientation')
    valid(senses['continuation']['actual']['devices']==sum(recorded['second']),'contacts')
    valid(senses['continuation']['direct']['islands']==core['succession']['without_b_model'],'cold')
    valid(senses['continuation']['pass']['devices']==0,'missing input')
    for role,q in [('B',b),('C',c)]:
        for name,flag in [('actual','selected_details'),('copy','sleeping_details')]:
            v=senses['scores'].get(role+' '+name,Counter())
            valid(v['actual']==q[flag]['score'] and v['direct']==q[flag]['direct'],'model or device')
            valid(v['n']==q[flag]['n'],'population')
    for name,origin in [('actual','M'),('ideal','good')]:
        entry=damage['totals'][name]
        view=tables[origin][5]
        valid((entry['B net'],entry['B people'],entry['C people'])==
              (view['score'],sum(view['first']),sum(view['second'])),'repairs')
    for name,q in [('first',b),('second',c)]:
        cases=checks[name]['leave_one_out']
        valid(len(cases)==16,'sensitivity')
        for row,delta in zip(cases,q['differences'],strict=True):
            valid(row['excess']==q['excess']-delta,'jackknife')
    for label,part in changed['totals'].items():
        if label.endswith('-normal'):
            valid(part==devices['totals'][label.removesuffix('normal')+'passive']['M'],'one use')
    for series in tables.values():
        for u,v in zip(series,series[1:]):
            for key in ('first','second'):
                valid(all(a>=b for a,b in zip(u[key],v[key],strict=True)),'nonmonotone contacts')
            for key in ('active','continued','seenB','seenC','both','linked','linkedTrue'):
                valid(u[key]>=v[key],'nonmonotone observations')
    valid(core['price']['choices']['0']['n']==core['price']['choices']['4']['n']==64,'price twins')


def execute(root,reference=True):
    base=root/'study'
    folder=root/'results'
    current=Path(__file__).resolve().parent
    for p in (root/'source'/'contact').iterdir():
        valid(p.is_file() and p.read_bytes()==(current/p.name).read_bytes(),'frozen launch package')
    valid((current/'conduct.py').read_bytes()==(root/'source'/'conduct.py').read_bytes(),'conductor')
    data={'review':review.execute(root),'desktop':desktop.audit(root)}
    for code in (display,trace,reflex,repair,sensitivity,orientation,stability,localnull,shortcut,consume):
        key=code.__name__.split('.')[-1]
        data[key]=code.display(base) if key=='display' else code.report(base)
    history=independent_history(base)
    compare(data['review'],data['display'],data['trace'],data['reflex'],data['repair'],
            data['sensitivity'],history,data['consume'],data['shortcut'],data['orientation'])
    valid(data['desktop']['models']==data['review']['raw']['models'],'actual model mix')
    valid(data['desktop']['summary']['reconciled']==data['review']['raw']['events'],'event stream')
    form=data['review']['forms']
    matched=data['stability']['matched']
    valid(matched['pairs']==form['paired']['same_different_form'],'matched repertoires')
    for fee in ('0','4'):
        valid(data['stability']['all']['moving_names_fixed_lamps '+fee]==
              form['groups']['cost'+fee]['native_hits'],'movement')
    pool=data['localnull']['pools']
    cluster=data['trace']['sources']['M']['comparisons']
    for label,row in cluster.items():
        if label=='observed':
            continue
        for field in ('b_count','net','path_error'):
            check=pool[label][field]
            valid(abs(check['expectation']-row[field])<1e-8,'conditional mean')
            valid(check['observed']==cluster['observed'][field],'conditional observation')
    valid(abs(pool['all_k']['net']['expectation']-
              data['review']['exchange']['exchange']['equal_count_net'])<1e-8,'physical randomization')
    if reference:
        valid(data['review']['forms']==json.loads((folder/'first.json').read_text()),'stage zero')
        for key,values in data.items():
            left=(folder/(key+'-3.12.json')).read_bytes()
            right=(folder/(key+'-3.14.json')).read_bytes()
            valid(left==right,'interpreter mismatch '+key)
            valid(json.loads(left)==json.loads(json.dumps(values)),'archive mismatch '+key)
    check={k:sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in data.items()}
    return dict(digests=check,history=history,raw=data['desktop']['summary'],references=reference)


if __name__=='__main__':
    print(json.dumps(execute(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
