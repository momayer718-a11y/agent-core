"""Public read-only verification, including precommitted predictions and every intermediate index."""
from collections import Counter
import json
import sys
from . import (world as w, verify, history, pages, work, bench, wires, comparison,
               independent, prediction, symmetry, cycles, stress, figure, sensitivity, successors, rewired, replicas, contrasts, forecasts,
               rotate, preimages, first_answer, transfer, opportunities, same_answer, sequence, sides, paired_links, red_history)
from .surface import dump, require


def read(file):
    raw=(w.HERE/file).read_text()
    value=json.loads(raw)
    require(dump(value)+'\n'==raw,'not canonical '+file)
    return value


def audit_numbers(g,h,r,p):
    info=[v['info'] for v in h.values()]
    n=w.SIZE[g]
    trials=sum(len(v['try']) for v in info)
    passed=sum(v['end'] is None for v in info)
    rejects=sum(v['reject'] for v in info)
    look=sum(v['see'] for v in info)
    count=n+trials+look+rejects
    a=r['activity']
    require(r['complete'] and r['double_read'] and n==len(h)==a['visits']
            and a['passes']==passed and a['trials']==trials and a['numeric']==n-passed+trials,'visits')
    require(count==a['actions']==a['matched'] and a['commands']>=count and a['turns']>=n,'actions')
    assigned=Counter(u['case']['model'] for u in h.values())
    require(assigned==r['model_counts'] and len(assigned)==9,'models')
    if g==1:
        require(sorted(assigned.values())==[32]*3+[40]*6,'first allocation')
    else:
        require(set(assigned.values())=={28},'next allocation')
    host=r['host']
    limits=r['host_breaks']
    require(n==host['started']==host['returned'] and 1<=host['peak']<=3 and host['resumes']>=0
            and host['lists']>0 and host['order_mismatches']>=0,'host counts')
    require(limits==sorted(set(limits)) and all(0<i<n for i in limits)
            and len(limits)+1==r['verified_host_messages'],'technical breaks')
    require(r['visits_without_extra_tools']+len(r['scope_exceptions'])==n,'scope counts')
    require(p['visits']==p['closed_gates']==p['archived_databases']==n and p['generation']==g
            and p['extra_transfers']==p['untaken']==0 and p['contact_lists']==(0 if g==1 else n)
            and p['initial_graphs']==(48 if g==1 else 0) and p['seconds_max']>=p['seconds_median']>=0
            and p['starts']>0,'publication counts')
    require(sum(p['batch_sizes'].values())==p['remote_checks']
            and sum(int(k)*v for k,v in p['batch_sizes'].items())==n,'push coverage')
    return dict(visits=n,trials=trials,see=look,passes=passed,rejections=rejects,actions=count,
                remote_readbacks=p['remote_checks'],retries=p['push_retries'],
                configuration_counts=dict(assigned),peak=host['peak'],resumes=host['resumes'],
                order_mismatches=host['order_mismatches'],scope=len(r['scope_exceptions']),
                breaks=limits,commands=a['commands'],turns=a['turns'])


def chronology(g,numbers):
    data=read(f'chronology{g}.json')
    require(data['verified_readbacks']==2 and data['strictly_separated_boundaries']==g-1,'time boundary')
    if g==2:
        require(data['strict_duration_check'] is False and data['seals_in_interval']==588
                and data['consistent_durations']==587 and data['duration_exceptions']==[
                    dict(stage=2,sequence=166,case='02-RBV',elapsed_seconds=8347,
                         reported_ms=260840,difference_ms=8086160,seal_before_end_seconds=2)],
                'unaccounted timing exception')
        require(pages.replay(2)['02-RBV']['info']['seq']==166,'timing case')
    for key,k in [('distinct_visitors','visits'),('distinct_turns','turns'),('distinct_commands','commands')]:
        require(data[key]==sum(numbers[i][k] for i in range(1,g+1)),key)


def expected_first(h):
    d={}
    for method in (symmetry.files,prediction.files,rewired.files):
        d.update(method())
    for module in (work,cycles,comparison,bench,wires,stress,sensitivity,figure,contrasts,forecasts):
        d.update(module.files(h))
    d['advance.json']=dump(prediction.after(h))+'\n'
    return d


def expected_next(h,k):
    return {**successors.files(h,k),**forecasts.files(h,k),**replicas.files(h,k),**sensitivity.files(h,k),
            **rotate.files(h,k),**preimages.files(h,k),**first_answer.files(h,k),
            **transfer.files(h,k),**sides.files(h,k),**paired_links.files(h,k),**red_history.files(h,k)}


def check_recording(hashes,g):
    commits=history.log(history.git('rev-parse','HEAD').strip())
    seq=list(commits)
    first=hashes[1]
    stress.fixed_before(first)
    proof={}
    for name in ('prediction.json','advance.json','FORECASTS.md','forecasts.py','successors.py','test_successors.py',
                 'rotate.py','test_rotate.py'):
        file=history.PREFIX+name
        steps=[sha for sha,diff in commits.items() if any(t.split('\t')[-1]==file for t in diff)]
        require(len(steps)==1 and 'A\t'+file in commits[steps[0]],'altered prediction '+name)
        added=steps[0]
        proof[added+':'+file]=(w.HERE/name).read_text()
        if name in ('advance.json','FORECASTS.md'):
            require(seq.index(first[-1])<seq.index(added),'premature handoff')
        elif name=='prediction.json':
            require(seq.index(first[35])<seq.index(added)<seq.index(first[40]),'forecast date')
        if g>=2:
            require(seq.index(added)<seq.index(hashes[2][0]),'late forecast')
    history.blobs(proof)


def public(g=2,with_history=False):
    require(g in (1,2),'stage')
    require(verify.design()==133056,'paired action count')
    data={}
    numbers={}
    for i in range(1,g+1):
        h=data[i]=pages.replay(i)
        verify.audit(i,h)
        numbers[i]=audit_numbers(i,h,read(f'receipts{i}.json'),read(f'publication{i}.json'))
        chronology(i,numbers)
    outputs=expected_first(data[1])
    outputs.update(opportunities.files())
    if g>=2:
        outputs.update(expected_next(data[1],data[2]))
        outputs.update(same_answer.files(data[1],data[2]))
    symmetry.check_files(outputs,False)
    replay=independent.run(g,True)
    result=dict(through=g,paired_actions=133056,derived_files=len(outputs),counts=numbers,
                matched_panels=168,first_actions=replay['work']['actions'],
                all_swaps=replay['work']['all_swaps'],successor_predictions=252,
                balanced_profiles=read('sensitivity.json')['FBO']['metrics']['combined']['balanced']['total'])
    if g==2:
        times=read('chronology2.json')
        result.update(strict_duration_check=times['strict_duration_check'],
                      duration_exceptions=times['duration_exceptions'],
                      seals_in_interval=times['seals_in_interval'])
        result.update(strict=replay['next']['strict'],calibrations=replay['next']['calibration'],
                      conditional_predictions=replay['next']['predicted'])
    if with_history:
        through=2 if len(list(pages.live(2).glob('*.md')))>1 else g
        hashes=history.verify(through,strict=through==g)
        check_recording(hashes,through)
        if g==2:
            sequence.verify()
        result['historical_indices']=[len(hashes[x]) for x in range(1,g+1)]
    return result


if __name__=='__main__':
    print(dump(public(1 if '--first' in sys.argv else 2,'--history' in sys.argv)))
