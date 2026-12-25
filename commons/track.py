"""Follow an observed version, without writing to the study or passing the score to anyone."""
import ast
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from . import host,material,observe
from .panel import parse,require,Grid


def subtrees(code):
    return {ast.dump(p) for p in ast.walk(parse(code)) if isinstance(p,ast.expr)}


def named(words,key):
    if not words or words[0] not in ('calc','put','end'):
        return False
    text=' '.join(words[2:] if words[0]=='put' else words[1:])
    return re.search(r'\b'+re.escape(key)+r'\b',text) is not None


def follow(data,room=7,tick=1,arm='P',name='m3'):
    creation=(room,tick,arm)
    version=data['owners'][creation][name]
    require(version[:3]==creation,'missing original version')
    kind,formula=data['versions'][version]
    require(kind=='f','not a formula')
    pattern=ast.dump(parse(formula))
    seen=defaultdict(Counter)
    history=[]
    other=[]
    for key,v in data['visits'].items():
        i,t,g=key
        if i!=room:
            if any(a['expr'] and not a['pending'] and pattern in subtrees(code)
                   for a in v['details'] for code in [a['expr']]+[a['entry'][k][1] for *_,k in a['ref']]):
                other.append([i+1,t+1,g])
            continue
        if t<=tick:
            continue
        parent=host.parent(*key)
        accessible=data['owners'][parent].get(name)==version
        remains=data['owners'][key].get(name)==version
        facts=Counter(visits=1,present=int(accessible),kept=int(remains))
        if accessible:
            active=True
            require(v['initial'].get(name)==[kind,formula],'wrong visible version')
            for j,a in enumerate(v['details']):
                if version in a['read']:
                    facts['opened']=1
                if (active and facts['opened'] and a['action']=='calc' and not a['ref']
                        and a['expr']==formula):
                    facts['retyped']=1
                    observed=Grid(v['view'],a['entry']).run(formula)
                    stripped=Grid(v['view'],{}).run(formula)
                    facts['same_without_desk']=int(observed==stripped)
                    if j==len(v['details'])-2 and v['details'][-1]['mode']=='list':
                        facts['retyped_then_equal']=int(stripped[0]==v['outcome'])
                if version in a['ref']:
                    facts['ran']=1
                    if j==len(v['details'])-2 and v['details'][-1]['mode']=='list':
                        again=Grid(v['view'],a['entry']).run(a['expr'])
                        facts['called_then_equal']=int(again[0]==v['outcome'])
                    if a['action']=='put':
                        facts['incorporated']=1
                    if a['action']=='end':
                        facts['submitted']=1
                if active and (a['pending'] or a['action']=='reject') and named(a['args'],name):
                    facts['failed_reference']=1
                if a['action'] in ('put','drop','memo') and a['args'][1]==name:
                    active=False
                if active and a['action']=='put' and named(a['args'],name):
                    facts['saved_link']=1
            facts['undisturbed']=int(remains and not any(facts[n] for n in
                                        ['opened','ran','failed_reference','saved_link']))
            facts['lost']=int(not remains)
        for cls in ('all',v['group'],v['kind'],v['group']+' '+v['kind']):
            seen[cls].update(facts)
        history.append(dict(time=t+1,line=g,kind=v['kind'],model=v['model'],**facts))
    return dict(appearance=dict(seen),events=history,independent_exact=other),formula


def diagnostic(archive,study,code):
    # The true horizontal center did not appear in the panel. Use it only offline.
    source=archive.read_bytes()
    stamp=json.loads((study/'provenance.json').read_text())['geometry']
    require(sha256(source).hexdigest()==stamp['source'],'archived geometry changed')
    records=json.loads(source)['rows']
    summary=defaultdict(Counter)
    for n,(i,j,h,digest) in enumerate(stamp['refs']):
        item=records[i]
        layout=item['variants'][j]
        eligible=item['focus'][0] not in '倒浇喷搅擦扫刮洗剪按拧转升开合'
        row=material.geom(layout,eligible)
        require(item['hash']==h and material.digest(row)==digest and i*3+j==n,'wrong archive row')
        dest_x,_,dest_z=layout['target']
        def formula_for(data):
            value,flat=Grid(material.panel('G',[data],False),{}).run(code)
            require(flat and value[0] in (0,1),'unexpected output shape')
            return value[0]
        def fits(xc,zc,plane='z'):
            extent='c' if plane=='z' else 'b'
            return int(any(abs(x-xc)+a<=p/2 and abs(z-zc)+c<=q/2
                           for x,z,a,c,p,q in zip(*(row[k] for k in ('x',plane,'a',extent,'p','q')),strict=True)))
        u,v,w=layout['post']
        s=formula_for(row)
        require(s==fits(u,v,'y'),'observed formula differs from stated condition')
        xz=fits(u,w)
        target=fits(dest_x,dest_z)
        shifted=[formula_for(dict(row,u=[u+offset]*41)) for offset in (-17,17)]
        corrected=formula_for(dict(row,u=[dest_x]*41,y=row['z'],b=row['c'],v=[dest_z]*41))
        require(corrected==target,'axis and center probe')
        counts=Counter(n=1,original=s,xz=xz,target=target,center_x_diff=int(u!=dest_x),
                       center_x_is_zero=int(u==0),axes_flip=int(s!=xz),center_flip=int(xz!=target),
                       both_flip=int(s!=target),minus17_flip=int(shifted[0]!=s),plus17_flip=int(shifted[1]!=s),
                       either_shift=int(any(x!=s for x in shifted)))
        for cls in ('all','eligible' if eligible else 'excluded'):
            summary[cls].update(counts)
    return dict(summary)


def fragments(data):
    """Retrospective exact syntax containment in written formulas on different desks."""
    versions=[(src,value[1]) for src,value in data['versions'].items() if src[1]>=0 and value[0]=='f']
    pairs=[]
    reductions=[]
    for key,formula in versions:
        i,t,g,j,name=key
        pattern=ast.dump(parse(formula))
        for previous,other in versions:
            if previous[0]==i or previous[1]>=t:
                continue
            if pattern in subtrees(other):
                pairs.append(dict(previous_room=previous[0]+1,previous_time=previous[1]+1,
                                  new_room=i+1,new_time=t+1,name=name,
                                  full=pattern==ast.dump(parse(other))))
        v=data['visits'][key[:3]]
        if v['details'][-1]['mode']!='list' or data['owners'][key[:3]].get(name)!=key:
            continue
        try:
            matrix,flat=Grid(v['view'],v['final']).run(name)
        except ValueError:
            continue
        if flat:
            continue
        reduced=[sum(row) for row in matrix]
        reductions.append(dict(room=i+1,time=t+1,arm=g,name=name,n=len(reduced),
                               matches=sum(b==c for b,c in zip(reduced,v['outcome'],strict=True)),
                               explicit_in_final=bool(v['details'][-1]['ref'])))
    return dict(tree_containment=pairs,row_sums=reductions)


def report(study,source):
    data=observe.gather(study)
    record,expr=follow(data)
    return dict(history=record,diagnostic=diagnostic(source,study,expr),fragments=fragments(data))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),sort_keys=True,indent=2))
