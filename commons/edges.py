"""Observer-run, designed tests of archived numeric programs, separate from actual visits."""
from collections import Counter,defaultdict
import itertools
import json
from pathlib import Path
import sys

from . import material,observe,transfer
from .panel import require,Grid


def geometry():
    probes={}
    defaults=dict(x=0,y=14,z=0,a=3,b=2,c=3,u=25,v=14,w=5,p=20,q=18,g=1)
    def add(key,expected,one=None,**change):
        source=dict(defaults,**change)
        row={k:[v]*41 for k,v in source.items()}
        row['t']=list(range(1,42))
        if one:
            t,field,new=one
            row[field][t-1]=new
        require(expected==material.check_geometry(row),'edge mismatch '+key)
        probes[key]=(row,expected)
    for label,d in [('in',-.125),('at',0),('out',.125)]:
        for axis,n in zip('xyz',(8,30,8),strict=True):
            add('contact '+axis+' '+label,int(d<0),u=0,w=0,**{axis:n+d})
        for side in (-1,1):
            add('surface x'+str(side)+' '+label,2*int(d>0),x=side*(60+d),y=20,z=24)
            add('surface z'+str(side)+' '+label,2*int(d>0)+4*int(side<0),z=side*(36+d))
        add('floor '+label,2*int(d>0),y=2-.01-d)
        add('reach '+label,4*int(d>0),y=20,z=-24-d)
        for extent,pad in [('a',20),('c',18)]:
            add('projection '+extent+' '+label,8*int(d>0),**{extent:(pad+.01+d/64)/2})
    add('overlap only at 21',1,one=(21,'x',0),x=10,u=0,w=0)
    add('projection only at 21',0,one=(21,'a',12))
    add('projection only at 41',8,one=(41,'c',12))
    add('projection disabled',0,g=0,a=14,c=11)
    add('two projection failures',8,a=12,c=10)
    add('reach and surface and size',14,z=-40,a=13)
    add('clear',0)
    return probes


def ledger():
    probes={}
    def add(name,values,fee,expected):
        row={'fee':[fee]*16,'t':list(range(1,17))}
        for i,key in enumerate(('taken','good','tapped')):
            row[key]=[v[i] for v in values]
        require(len(values)==16 and material.check_ledger(row)==expected,'ledger boundary mismatch')
        probes[name]=(row,expected)
    for pick,good,probe,fee in itertools.product([0,1],[0,1],[0,1],[0,1,4]):
        state=(pick,good,probe)
        gain=(3 if good else -3) if pick else 0
        tag=''.join(map(str,(*state,fee)))
        add('uniform '+tag,[state]*16,fee,16*(gain-probe)-fee)
        add('last '+tag,[(0,0,0)]*15+[state],fee,gain-probe-fee)
    add('mixed',list(itertools.product([0,1],repeat=3))*2,4,-12)
    add('early probes',[(0,0,1)]*3+[(1,1,1)]*2+[(1,0,0)]+[(0,1,0)]*10,1,-3)
    return probes


def outcomes(panel,expr,desk):
    try:
        output,flat=Grid(panel,desk).run(expr)
    except ValueError:
        return None
    if not flat or not all(v==int(v) and abs(v)<=10**6 for v in output):
        return None
    return list(map(int,output))


def equal_axes(prediction):
    axes=[]
    for axis in 'xyz':
        vals=[prediction.get('contact '+axis+' '+s) for s in ('in','at','out')]
        if vals==[1,1,0]:
            axes.append(axis)
    return ''.join(axes)


def report(data):
    kits={'G':geometry(),'L':ledger()}
    env=transfer.Offline(data)
    report=defaultdict(Counter)
    cases=[]
    repeats=defaultdict(list)
    failures=defaultdict(Counter)
    for key,visit in data['visits'].items():
        if not visit['view']['request']:
            continue
        i,t,g=key
        last=visit['details'][-1]
        k=visit['kind']
        expr=last['expr']
        if not expr:
            continue
        kit=kits[k]
        panel=material.panel(k,[v[0] for v in kit.values()],True)
        truth=[v[1] for v in kit.values()]
        res=outcomes(panel,expr,last['entry'])
        metrics=env.test(i,k,env.evaluate(k,expr,last['entry']))
        here=visit['outcome']==data['book'][i]['times'][t]['key']
        flags=Counter(programs=1,computed=int(res is not None),passed=int(res==truth),source=int(here),
                      outside=metrics['outside_full'],whole=metrics['every'],saved_use=int(bool(last['previous'])),
                      whole_but_fails=int(metrics['every'] and res!=truth),
                      admitted_but_fails=int(here and res!=truth))
        result={} if res is None else dict(zip(kit,res,strict=True))
        axes=equal_axes(result) if k=='G' else ''
        flags.update(any_inclusive=int(bool(axes)),three_inclusive=int(axes=='xyz'))
        bad=[] if res is None else [name for name,(_,value) in kit.items() if result[name]!=value]
        if bad:
            failures[k].update(bad)
        syntax=material.digest(observe.normalize(expr))
        if res is not None and bad:
            repeats[k,tuple(res)].append((i,visit['model'],syntax,bool(last['previous']),axes))
        stage='later' if t>=6 else 'discovery'
        for group in (k,k+' '+stage,k+' '+g,k+' '+visit['model'],'all'):
            report[group].update(flags)
        cases.append(dict(room=i+1,tick=t+1,arm=g,model=visit['model'],kind=k,history=int(bool(last['previous'])),
                          axes=axes,failed=bad,syntax=syntax,finite=int(res is not None),archive=metrics['every']))
    identical=[]
    for (k,out),entries in repeats.items():
        rooms={e[0] for e in entries}
        if len(rooms)<2:
            continue
        identical.append(dict(kind=k,visits=len(entries),rooms=len(rooms),models=sorted({e[1] for e in entries}),
                              forms=len({e[2] for e in entries}),prior=sum(e[3] for e in entries),axes=entries[0][4]))
    return dict(size={k:len(v) for k,v in kits.items()},groups=dict(report),cases=cases,
                repeated_error=identical,failures=dict(failures))


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve())),indent=2,sort_keys=True))
