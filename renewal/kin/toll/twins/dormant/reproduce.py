"""Read-only independent replay, report checks and historical publication audit."""
import argparse
from collections import Counter
import json
from . import (world as w, pages, independent, history as hist, verify, baselines, evidence,
               trajectory as tr, metrics, cold, repeats, splice, draw, sequence, audit_report, crosscheck)
from .surface import require,dump


def saved(name):
    return json.loads((w.HERE/name).read_text())


def match(items):
    for name,v in items.items():
        path=w.HERE/name
        require(path.read_text()==evidence.canonical(v),'different file '+name)
    return len(items)


def prior():
    hashes=hist.verify()
    log=hist.log(hist.git('rev-parse','HEAD').strip())
    frozen={
        '526f1fc29dcb3743a821fddbfe95a1e5e5cf5b5b':(hashes[2][168],['habit.json','habit.py']),
        'f0ba182f1e885c5cea240033a5a12500958e46cb':(hashes[4][0],['PROBES.md']),
        'a96857de1a0d211c34e39a7bfb70987177fe41a8':(hashes[4][0],['probes.py']),
        'bae179b37d2f2f4c0bf6c4ef76596f884ece1188':(hashes[4][0],['shock.py']),
        '95307fc4dcb9391739e910f569225eb50e548e68':(hashes[4][0],['fieldnotes/393-no-label.md']),
        '4433e063656e649234a73b0d2ddf3e455f5f00bd':(hashes[4][0],['unlabeled.py'])}
    keys=list(log)
    for ref,(before,files) in frozen.items():
        require(keys.index(ref)<keys.index(before),'late analysis specification')
        for name in files:
            f=name if name.startswith('fieldnotes/') else hist.PREFIX+name
            edits=[sha for sha,changes in log.items() if any(op.split('\t')[1]==f for op in changes)]
            require(edits==[ref] and 'A\t'+f in log[ref],'analysis changed '+name)
    return sum(map(len,hashes.values()))


def sealed_summary(i,visits,aggregate):
    meta=saved(f'receipts{i}.json')
    pub=saved(f'publication{i}.json')
    clock=saved(f'chronology{i}.json')
    n=w.SIZE[i]
    require(meta['double_read'] and meta['complete'] and not meta['scope_exceptions'] and
            meta['visits_without_extra_tools']==n and meta['host']['peak']<=3,'scope')
    require(meta['host']['started']==meta['host']['returned']==len(visits)==n,'seat count')
    q=meta['activity']
    tests=sum(len(r['tests']) for r in visits.values())
    passed=sum(not r['answer']['picks'] for r in visits.values())
    refused=sum(r['info']['reject'] for r in visits.values())
    require(q['matched']==q['actions']==q['commands'] and q['visits']==q['turns']==n and
            q['trials']==tests and q['passes']==passed,'command totals')
    views=sum(r['info']['see'] for r in visits.values())
    require(q['matched']==views+n+tests+refused,'unexpected count of operations')
    require(meta['model_counts']==Counter(r['case']['model'] for r in visits.values()),'assignment')
    require(pub['closed_gates']==pub['archived_databases']==pub['visits']==n and
            pub['extra_transfers']==pub['untaken']==0 and
            sum(int(k)*v for k,v in pub['batch_sizes'].items())==n and
            sum(pub['batch_sizes'].values())==pub['remote_checks'],'publication')
    aggregate.update(visitors=n,trials=tests,commands=q['matched'],passes=passed,
                     views=views,rejected=refused,retries=pub['push_retries'],checks=pub['remote_checks'])
    require(clock['distinct_visitors']==clock['distinct_turns']==aggregate['visitors'] and
            clock['distinct_commands']==aggregate['commands'] and
            clock['strictly_separated_boundaries']==w.waves(i)[-1]-1 and
            clock['duration_agree']+len(clock['duration_exceptions'])==aggregate['visitors'] and
            clock['strict_duration_check']==(not clock['duration_exceptions']),'timing')
    aggregate['duration_exceptions']=len(clock['duration_exceptions'])


def replay():
    h={}
    totals=Counter()
    for i in w.STAGES:
        current=pages.replay(i)
        verify.audit(i,current)
        sealed_summary(i,current,totals)
        h.update(current)
        raw,report=independent.read(w.waves(i)[-1])
        require(report==saved(f'replay{i}.json') and h.keys()==raw.keys(),'independent inventory')
        for key,d in raw.items():
            q=metrics.observation(h[key])
            require(d=={name:q[name] for name in d},'different public outcome '+key)
    require(len(h)==924,'incomplete')
    return h,totals


def earlier_reports(h):
    pred=baselines.generate()
    files={'BASELINES.md':baselines.report(pred),'baselines.json':pred,
           'first-return.svg':draw.first_return(h)}
    for n in range(1,13):
        files[f'g{n:02}.md']=tr.report(n,tr.values(h,n))
    for n in [3,6,10]:
        files[f'COLD-{n:02}.md']=cold.summary(cold.compute(h,n))
    for n in [2,3]:
        files[f'CUTS-{n:02}.md']=splice.report(splice.prove(h,n))
    files['REPEATS-08.md']=repeats.report(repeats.compute(h,8))
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exhaustive',action='store_true',help='enumerate all 2,247,336 decisions')
    parser.add_argument('--history',action='store_true',help='require Git history through the previous experiment')
    args=parser.parse_args()
    print('design actions enumerated',verify.design(args.exhaustive),flush=True)
    h,totals=replay()
    print('public visits and local receipt totals',dump(totals),flush=True)
    last=evidence.late(h)
    last['AUDIT.md']=audit_report.report(h,last['probes.json'])
    last['crosscheck.json']=crosscheck.read()
    checked=match(earlier_reports(h))+match(evidence.early(h))+match(last)
    print('exact regenerated reports',checked,flush=True)
    if args.history:
        print('historical visit commits and indices',prior())
        match({'TIMELINE.md':sequence.report()})
        print('pre-completion note sequence matched')


if __name__=='__main__':
    main()
