"""Read the independent schedule and payoff bits; check the invariants of the intervention."""
from collections import Counter
from itertools import combinations
from .. import crosscheck as alt,metrics as primary
from ..surface import require,dump
from . import world as w,pages,metrics


def independent():
    order=sorted(((b,t) for b in range(37,55) for t in 'JLM'),
                 key=lambda item:alt.encode(['prism',4],item))
    require(order==list(w.order(4)),'different roster')
    views={}
    for b in range(37,55):
        cells,raw=alt.schedule(b,2)
        row=122 if b%2==1 else 123
        rewards=[alt.reward(i,1) for i in cells]
        top=[t for t in raw if rewards[t]==max(rewards)]
        slot=[i for i,t in enumerate(top) if cells[t]//7==row]
        require(len(slot)==3 and len(top)==12,'unexpected count')
        i=slot[0]
        top[i],top[0]=top[0],top[i]
        slot[0]=0
        first,second,third=[top[j] for j in slot]
        triple=(first,second,third)
        require(len({tuple(alt.reward(cells[t],e) for e in range(7)) for t in triple})==1,
                'unequal scores')
        for n,t in enumerate('JLM'):
            rotated=list(top)
            for place,instant in zip(slot,triple[n:]+triple[:n],strict=True):
                rotated[place]=instant
            views[f'04-{b:02}-{t}']=dict(peaks=rotated,scores=rewards,model=alt.MODEL[(b+3)%9],
                                        trio=triple)
    return views


def design():
    cases=w.wave(4,w.initial(1))
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','design changed')
    require(Counter(c['model'] for c in cases)=={k:6 for k in w.MODELS},'unbalanced models')
    expected=independent()
    for c in cases:
        r=expected[c['id']]
        v=c['view']
        require(c['incident']==1 and c['model']==r['model'] and v['dust']==r['scores']
                and sorted(v['sight'])==list(range(882)) and
                [t for t in v['sight'] if v['dust'][t]==256]==r['peaks'],'intervention')
    for b in w.SEEDS:
        a=[c['view'] for c in cases if c['seed']==b]
        for v,y in combinations(a,2):
            require(v['dust']==y['dust'] and sum(p!=q for p,q in zip(v['sight'],y['sight'],
                        strict=True))==3,'other part changed')
    return expected


def audit(a,h,strict=True):
    require(a==1 and (not strict or len(h)==54),'missing seats')
    views=design()
    for k,rec in h.items():
        c=rec['case']
        b=c['seed']
        altrow=alt.panel(k,b,2,1,pages.page(rec),c['model'],views[k]['peaks'])
        require((altrow['value'],altrow['word'])==(rec['answer']['score'],rec['info']['end']),
                'wrong landing')
        for x in 'KD':
            echo=altrow['new'] and alt.transport(b,altrow['addr'],x)==1
            require(echo==primary.event(rec,x)['echo'],'wrong counterfactual')
        require(not w.consequence(rec),'a real successor')
    return primary.describe(h)


def check():
    h=pages.replay(1)
    summary=audit(1,h)
    report=metrics.result(h)
    require(report['summary']['maximum']==summary['maxed'],'maxima')
    return dict(records=summary,**report)


if __name__=='__main__':
    print(dump(check()))
