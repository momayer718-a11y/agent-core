"""Offline from a clean publication. No browser, model, network or original database."""
import json
import sys
from collections import Counter
from . import forecast,prediction_check,twoskies,signatures,words
from . import (anchor,visibility,world as w,extract,verify,report,history,recognition,reference,price,twoviews)
from .surface import dump,require
from . import equivalence,diagnosis,orbit,alternate,appendix,lens,holdout,figures
from . import unseen,timeline,shadows,audit_index,repair,narrow,fault,origin_test,draft
from .relay import verify as relay,history as rh
from .prism import verify as diagnostic,history as ph


def compare(filename,text):
    require((w.HERE/filename).read_text()==text,'different file '+str(filename))


def read_evidence(a,material):
    evidence=json.loads((w.HERE/f'evidence{a}.json').read_text())
    r=evidence['receipt']
    act,host=r['activity'],r['host']
    pub=evidence['publication']
    timed=evidence['cumulative']
    n=material['visits']
    launch=json.loads((w.HERE/f'allocation{a}.json').read_text())
    require(launch['models']==material['models'] and launch['fresh']==launch['medium']==n and
            launch['ordered'] and launch['individual_prompt_text_checked'] is False,'wrong launch summary')
    require(evidence['group']==a and r['complete'] and r['double_read'] and not r['scope_exceptions']
            and 1<=host['peak']<=3 and r['model_counts']==material['models'] and
            r['visits_without_extra_tools']==act['visits']==host['started']==host['returned']==n,
            'wrong visit summary')
    require(act['matched']==act['actions'] and act['trials']==material['trials'] and
            act['passes']==material['abstentions'],'different actions')
    require(n==pub['closed_gates']==pub['archived_databases']==pub['visits']
            ==sum(int(k)*v for k,v in pub['batch_sizes'].items())
            and sum(pub['batch_sizes'].values())==pub['remote_checks']
            and pub['extra_transfers']==pub['untaken']==0,'bad publication summary')
    require(timed['verified_readbacks']==2 and
            timed.get('distinct_visitors',timed.get('total_distinct'))==(a*288 if a<=2 else 630 if a==3 else 792)
            and timed['strictly_separated_boundaries']==(4*a-1 if a<=2 else 8 if a==3 else 11),'bad cohort summary')
    post=act.get('closed',0)
    require(post==int(a==2) and act['commands']==act['actions']+post+
            sum(v['calls'] for v in evidence['technical']),'unaccounted command')
    require(evidence['strict_calls']==(not evidence['technical']),'unreported exception')
    return {'actions':act['actions'],'commands':act['commands'],'closed':n,
            'strict_exceptions':len(evidence['technical']),'after_sealing':post}


def check(upto=4,git=False):
    require(upto in (1,2,3,4),'1 for first, 2 for main experiment, 3 with rotation, 4 for all')
    compare('orders.json',dump(w.parameters())+'\n')
    require(extract.verify()==22,'different source')
    design=verify.design()
    require(design['landings']==476280,'instrument coverage')
    compare('recognition.json',dump(recognition.structural())+'\n')
    compare('RECOGNITION.md',recognition.report(recognition.structural()))
    compare('twoviews.json',dump(twoviews.report())+'\n')
    compare('price.json',dump(price.report())+'\n')
    compare('reference.json',dump([reference.predict(a) for a in w.STAGES])+'\n')
    compare('equivalence.json',dump(equivalence.proof())+'\n')
    compare('witness.svg',figures.witness())
    diagnostic.design()
    relay.design()
    data={}
    total=Counter()
    for a in range(1,min(upto,2)+1):
        files=report.produce(a)
        files.update(diagnosis.report(a))
        files.update(orbit.report(a))
        files.update(alternate.note(a))
        for key,value in files.items():
            compare(key,value)
        material=json.loads(files[f'counts{a}.json'])
        total.update(read_evidence(a,material['checked'][str(a)]))
        data['primary']=material['double_check']
    if upto>=2:
        for name,value in (anchor.render()|visibility.render()).items():
            compare(name,value)
        compare('correction.svg',figures.correction())
        compare('gift.svg',figures.gift())
        for key,value in (holdout.render()|shadows.render()|repair.render()|narrow.render()|fault.render()|origin_test.render()|draft.render()).items():
            compare(key,value)
    if upto>=3:
        d=diagnostic.check()
        compare('prism/counts.json',dump(d)+'\n')
        compare('prism/observations.md',appendix.prism(d))
        total.update(read_evidence(3,d['records']))
        data['rotation']={k:d['summary'][k] for k in ('seeds','matched','complete','same','maximum')}
    if upto==4:
        r=relay.check()
        compare('relay/counts.json',dump(r)+'\n')
        compare('relay/observations.md',appendix.relay(r))
        compare('forecast.json',dump(forecast.paths())+'\n')
        for key,value in (unseen.render()|prediction_check.render()|twoskies.render()|signatures.render()|words.render()).items():
            compare(key,value)
        compare('lens.html',lens.render())
        compare('AUDIT.md',audit_index.render())
        compare('summary.svg',figures.summary())
        total.update(read_evidence(4,r['records']))
        data['relay']=dict(comparison=r['eligible']['twice'],passes=r['prediction'])
    if git:
        n=2 if upto>=2 else 1
        # A reader may ask for the first group while later arrivals are already present.
        later=any((w.HERE/'second').glob('0*.md'))
        history_data=history.verify(2 if later else n,strict=n==2 or not later)
        if upto>=3:
            extra=ph.verify()[1]+(rh.verify()[1] if upto==4 else [])
        else:
            extra=[]
        if upto==4:
            compare('TIMELINE.md',timeline.report())
        data['separate_commits']=sum(len(history_data[i]) for i in range(1,n+1))+len(extra)
        require(data['separate_commits']==total['closed'],'missing public commit')
    return dict(instrument=design,local_summary_checked=dict(total),**data)


if __name__=='__main__':
    print(dump(check(next((int(k) for k in sys.argv[1:] if k.isdigit()),4),'--history' in sys.argv)))
