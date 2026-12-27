"""Read-only public reproduction. Use a full git checkout with --history."""
from collections import Counter
import json
import sys
from . import (world as w, pages, verify, history, first, second, third, minimum, independent, replication, matched, labels, renaming, exchange, four, returning, prefix,
               biography, hidden, chain, digits, yesterday, habits, collision, reassign, authorship, plates, theory, inverse, letters, relay)
from .surface import dump,require


def read(file):
    raw=(w.HERE/file).read_text()
    val=json.loads(raw)
    require(dump(val)+'\n'==raw,'noncanonical aggregate')
    return val


def audit_numbers(g,h,r,p):
    info=[t['info'] for t in h.values()]
    n=w.SIZE[g]
    trials=sum(len(v['try']) for v in info)
    passes=sum(v['end'] is None for v in info)
    rejects=sum(v['reject'] for v in info)
    look=sum(v['see'] for v in info)
    commands=n+trials+look+rejects
    a=r['activity']
    require(r['complete'] and r['double_read'] and n==len(h)==a['visits']
            and a['passes']==passes and a['trials']==trials and a['numeric']==n-passes+trials,
            'visit aggregate')
    require(commands==a['actions']==a['matched'] and a['commands']>=commands and a['turns']>=n,
            'actions')
    require(Counter(u['case']['model'] for u in h.values())==r['model_counts'],'labels')
    host=r['host']
    require(n==host['started']==host['returned'] and 1<=host['peak']<=3
            and host['resumes']>=0 and host['lists']>0 and host['order_mismatches']>=0,
            'host counts')
    require(r['visits_without_extra_tools']+len(r['scope_exceptions'])==n,'scope counts')
    require(p['visits']==p['closed_gates']==p['archived_databases']==n and p['generation']==g
            and p['extra_transfers']==p['untaken']==0 and p['contact_lists']==(0 if g==1 else n)
            and p['seconds_max']>=p['seconds_median']>=0 and p['starts']>0,'publication counts')
    require(sum(p['batch_sizes'].values())==p['remote_checks']
            and sum(int(k)*v for k,v in p['batch_sizes'].items())==n,'unconfirmed index')
    return dict(visits=n,trial=trials,see=look,passes=passes,rejections=rejects,actions=commands,
                remote_readbacks=p['remote_checks'],retries=p['push_retries'],
                sessions_per_label=n//9,peak=host['peak'],resumes=host['resumes'],
                order_mismatches=host['order_mismatches'],scope=len(r['scope_exceptions']))


def public(g=3,with_history=False):
    require(g in w.STAGES,'stage')
    require(verify.design()==45360,'action space')
    h={}
    reports={}
    for j in range(1,g+1):
        h[j]=pages.replay(j)
        verify.audit(j,h[j])
        reports[j]=audit_numbers(j,h[j],read(f'receipts{j}.json'),read(f'publication{j}.json'))
    material=theory.gather()
    theory.save({'THEORY.md':theory.note(material),'theory.json':dump(material)+'\n'},False)
    for module in (inverse,letters,relay,renaming,habits):
        theory.save(module.files(),False)
    for module in (first,minimum,plates,matched):
        theory.save(module.files(h[1]),False)
    if g>=2:
        theory.save(yesterday.files(h[2]),False)
        theory.save(collision.files(h[1],h[2]),False)
        theory.save(four.files(h[1],h[2]),False)
        theory.save(exchange.files(h[1],h[2]),False)
        theory.save(matched.files(h[1],h[2]),False)
        theory.save(second.files(h[1],h[2]),False)
        theory.save(authorship.files(h[1],h[2]),False)
    if g>=3:
        theory.save(yesterday.files(h[2],h[3]),False)
        theory.save(biography.files(h[1],h[2],h[3]),False)
        theory.save(hidden.files(h[1],h[2],h[3]),False)
        theory.save(chain.files(h[1],h[2],h[3]),False)
        theory.save(digits.files(h[1],h[2],h[3]),False)
        theory.save(reassign.files(h[1],h[2],h[3]),False)
        theory.save(labels.files(h[1],h[2],h[3]),False)
        theory.save(third.files(h[1],h[2],h[3]),False)
        theory.save(authorship.files(h[1],h[2],h[3]),False)
    for generation in range(1,g+1):
        if generation>=2:
            theory.save(prefix.files(h[generation],generation),False)
        theory.save(returning.files(*(h[i] for i in range(1,generation+1))),False)
    standalone=independent.load(g)
    independent.verify(standalone)
    if g>=2:
        replication.main(standalone)
    if with_history:
        hashes=history.verify(g)
        require(all(len(hashes[i])==w.SIZE[i] for i in h),'commit count')
    return reports


if __name__=='__main__':
    limit=next((int(arg) for arg in sys.argv[1:] if arg.isdigit()),3)
    print(dump(public(limit,'--history' in sys.argv)))
