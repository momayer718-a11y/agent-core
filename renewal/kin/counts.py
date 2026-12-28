"""Public consistency checks. These cannot authenticate a private command log."""
from collections import Counter
import argparse
import json

from . import pages as first
from .pulse import pages as second
from .surface import dump,require


def group(rows):
    n=len(rows)
    p=sum(t['info']['end'] is None for t in rows)
    reject=sum(t['info']['reject'] for t in rows)
    trials=sum(len(t['tests']) for t in rows)
    reads=sum(t['info']['see'] for t in rows)
    return dict(visits=n,passes=p,trials=trials,rejected=reject,reads=reads,
                numeric=trials+n-p,actions=reads+trials+reject+n)


def checks(edition):
    h=edition.replay()
    root=edition.LIVE.parent
    info=json.loads((root/'receipts.json').read_text())
    pub=json.loads((root/'publication.json').read_text())
    report=group(list(h.values()))
    n=report['visits']
    require(info['complete'] and info['double_read'],'not final')
    for k in ('visits','passes','trials','numeric','actions'):
        require(info['activity'][k]==report[k],'totals '+k)
    require(info['activity']['matched']==report['actions'],'matched')
    require(info['host']['started']==n==info['host']['returned'] and 1<=info['host']['peak']<=3,
            'attendance')
    require(info['visits_without_extra_tools']+len(info['scope_exceptions'])==n,'scope')
    require(Counter(t['case']['model'] for t in h.values())==info['model_counts'],'allocations')
    require(pub['visits']==n==pub['closed_gates']==pub['archived_databases'] and pub['untaken']==0,
            'closure')
    require(pub['transfers']==int(edition==first),'transfers')
    require(0<=pub['seconds_median']<=pub['seconds_max'],'timestamps')
    require(sum(pub['batch_sizes'].values())==pub['remote_checks'] and
            sum(int(k)*v for k,v in pub['batch_sizes'].items())==n,'publication totals')
    stages=('N','DE','UV','PM') if edition==first else ('F','C')
    tags={k:group([t for t in h.values() if t['case']['task'] in k]) for k in stages}
    require(sum(v['visits'] for v in tags.values())==n,'stages')
    return dict(total=report,stages=tags)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--first-only',action='store_true')
    arg=p.parse_args()
    print(dump(checks(first)))
    if not arg.first_only:
        print(dump(checks(second)))
