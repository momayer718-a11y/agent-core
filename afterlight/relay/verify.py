"""Rebuild the displayed order, execute the movements and infer actual successor conditions."""
from collections import Counter
from . import pages,world as w,metrics
from .. import crosscheck as other,metrics as main
from ..surface import dump,require


def design():
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','roster changed')
    counts=Counter()
    for g in (1,2,3):
        expected=sorted(((b,t) for b in range(55,73) for t in ('O' if g==1 else 'KDPQ')),
                        key=lambda y:other.encode(['receive',g],y))
        require(expected==list(w.order(g)),'schedule error')
        for b,t in expected:
            model=other.MODEL[(b-1+(g-1)*4)%9]
            require(w.model(b,g)==model,'model')
            counts[model]+=1
    require(counts==Counter({model:18 for model in other.MODEL}),'unequal participation')
    checked=0
    for b in range(55,73):
        placements,gaze=other.schedule(b,2)
        for e in range(7):
            values=[other.reward(x,e) for x in placements]
            top=max(values)
            visible=[i for i in gaze if values[i]==top]
            for g in (2,3):
                for t in 'KDPQ':
                    q=w.panel(b,g,e,t)
                    shown=[i for i in q['sight'] if q['dust'][i]==top]
                    require(q['dust']==values and sorted(q['sight'])==list(range(882)) and
                            shown==(visible[1:]+visible[:1] if g==2 and t in 'PQ' else visible),'other change')
                    checked+=1
    return dict(checked=checked,models=dict(counts))


def audit(a,h,strict=True):
    require(a==1 and (not strict or len(h)==162),'incomplete')
    design()
    actual={}
    for key,r in sorted(h.items()):
        c=r['case']
        b,g,e,t=[c[k] for k in ('seed','gen','incident','task')]
        require(e==(1 if g==1 else actual[w.parent(g,b,t),t]),'acknowledgement')
        addrs,gaze=other.schedule(b,2)
        if g==2 and t in 'PQ':
            values=[other.reward(x,e) for x in addrs]
            high=max(values)
            peaks=[i for i in gaze if values[i]==high]
            gaze=peaks[1:]+peaks[:1]
        v=other.panel(key,b,2,e,pages.page(r),c['model'],gaze)
        require(v['value']==r['answer']['score'] and v['word']==r['info']['end'],'wrong action')
        expected={}
        for letter in ('KDPQ' if g==1 else t if g==2 else ''):
            branch='K' if letter in 'KP' else 'D'
            out=other.transport(b,v['addr'],branch)
            actual[key,letter]=out
            expected[letter]=out
            require(metrics.event(r,branch)['echo']==(v['new'] and out==1),'unmatched echo')
        require(expected==w.consequence(r),'different transmission')
    return main.describe(h)


def check():
    h=pages.replay(1)
    return dict(records=audit(1,h),**metrics.results(h))


if __name__=='__main__':
    print(dump(check()))
