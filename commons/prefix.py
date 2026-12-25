"""Read-only description of the sealed prefix captured at the first technical pause."""
from collections import Counter,defaultdict
from contextlib import closing
import json
from pathlib import Path
import sys

from . import copies,desktop,echo,edges,host,masks,observe,origin,raw,track,transfer,unasked,union,verify
from .panel import require


def report(root,previous):
    folder=root/'work/pause-199'
    base=root/'study'
    stamp=verify.checkpoint(root)
    prefix=json.loads((folder/'prefix.json').read_text())
    receipts=desktop.collect(root,folder,False)
    require(not receipts['residual'] and receipts['totals']['seats']==len(prefix),'desktop prefix')
    data=observe.gather(base,5,prefix=prefix)
    scores=defaultdict(Counter)
    pairs=defaultdict(Counter)
    visits=data['visits']
    ledger=defaultdict(Counter)
    states={}
    with closing(host.connect(base)) as db:
        for key,v in visits.items():
            i,t,arm=key
            token=host.name(*key)
            events=list(db.execute('select cmd,reply from ops where token=? order by seq',(token,)))
            parent=host.parent(*key)
            origins=states[parent] if parent else {a:(-1,'',0) for a in v['initial']}
            inputs=data['book'][i]['times'][t]
            actual,owners,answer,tally=raw.reconstruct(events,v['initial'],origins,inputs['rows'],t,arm)
            require(v['outcome']==answer['answer'] and actual==v['final'],'prefix independent replay')
            states[key]=owners
            ledger[v['group']].update(tally)
            if not v['view']['request']:
                continue
            truth=list(map(raw.truth,inputs['rows']))
            require(truth==inputs['key'],'prefix key')
            correct=0 if v['outcome'] is None else sum(a==b for a,b in zip(v['outcome'],truth,strict=True))
            rec=Counter(jobs=1,rows=len(truth),correct=correct,exact=int(v['outcome']==truth),
                        submitted=int(v['outcome'] is not None))
            scores[arm].update(rec)
            scores[arm+v['kind']].update(rec)
            if (i,t,'W') in visits and (i,t,'R') in visits:
                w,r=(visits[i,t,x] for x in 'WR')
                require(w['view']==r['view'],'pair input')
                rec['same_origin']=int(w['initial']==r['initial'])
                pairs[arm].update(rec)
    timeline=observe.flows(data)
    for group,counts in ledger.items():
        for field,value in counts.items():
            require(value==timeline['totals'][group][field],'prefix count')
    original=json.loads((previous/'study/memory.json').read_text())
    # Do not run the primary seven-tick test on this prefix.
    require('primary' not in timeline,'incomplete wave used for endpoint')
    return dict(checkpoint=stamp,application=receipts,by_phase=timeline['totals'],echo=echo.report(data),
                jobs=dict(scores),comparable=dict(pairs),origin=origin.measure(data),
                track=track.follow(data)[0],transfer=transfer.measure(data),
                unasked=unasked.measure(data)['question'],masks=masks.measure(data,original),
                union=union.report(data,original),gaps=copies.restoration(data,original),
                boundary=edges.report(data),copies=copies.report(data))


if __name__=='__main__':
    print(json.dumps(report(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True,indent=2))
