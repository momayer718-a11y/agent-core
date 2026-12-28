"""Default is a read-only, offline replay. Output files never control a live exposure."""
from collections import Counter
import json
import sys

from . import (common, illustrate, metrics, pages, reentry, relation, tables,
               verify, visibility, witness)
from .surface import require


def json_text(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n'


def lower_choices(history):
    """Record weaker actual submissions without replacing them."""
    result = {}
    for k,r in history.items():
        trials = [v for v in r['tests'] if len(v['picks'])<=r['view']['height']*5]
        best = max((v['n'] for v in trials),default=0)
        if best>r['answer']['n']:
            result[k]=dict(known=best,actual=r['answer']['n'])
    return result


def products(h):
    results = metrics.report(h)
    rows = common.report(h)
    return {'results.json':json_text(results),'common.json':json_text(rows),
            'lower.json':json_text(lower_choices(h)),
            'FIFTH.md':tables.comparison(results),'TRACE.md':tables.trajectory(results),
            'COMMON.md':tables.rows_report(h),'RELATION.md':relation.table(h),
            'SAME.md':tables.calibration(h),'CHOICES.md':witness.table(h),
            'REENTRY.md':reentry.describe(h),'VISIBILITY.md':visibility.table(h),
            'trajectory.svg':illustrate.trajectory_figure(h),'exchange.svg':illustrate.exchange_figure(h),
            'channel.svg':illustrate.transfer_figure(h),'shift.svg':illustrate.relation_figure(h)}


def receipts(h,raw):
    host,counts = raw['host'],raw['activity']
    require(raw['complete'] and raw['double_read'] and raw['model_counts']==dict(
        Counter(r['case']['model'] for r in h.values())), 'private aggregation')
    require(host['peak']<=3 and host['started']==host['returned']==counts['visits']==len(h),
            'seat mismatch')
    attempts = sum(len(r['tests']) for r in h.values())
    empty = sum(r['info']['end'] is None for r in h.values())
    operations = attempts+len(h)+sum(r['info']['see']+r['info']['reject'] for r in h.values())
    require(counts['trials']==attempts and counts['passes']==empty and
            counts['numeric']==attempts+len(h)-empty and
            counts['matched']==counts['actions']==operations,'action count')
    require(raw['visits_without_extra_tools']+len(raw['scope_exceptions'])==len(h),'tool count')


def run(write=False):
    h=pages.replay()
    files=products(h)
    for name,body in files.items():
        p=verify.HERE/name
        if write and not p.exists():
            with p.open('x') as out:
                out.write(body)
        require(p.read_text()==body,'output mismatch '+name)
    if not write:
        receipts(h,json.loads((verify.HERE/'receipts.json').read_text()))
    print('verified',len(h),'visits,',len(verify.audit(h)),'slots,',len(files),'outputs')


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--create-missing']),'unsupported options')
    run(bool(sys.argv[1:]))
