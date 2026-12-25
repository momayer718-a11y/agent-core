"""Check the host event order against the fixed allocation, independent of file times."""
from collections import Counter
from . import history
from .environments import check,TOTAL


def timeline(rows,events):
    plan=[r for r in sorted(rows,key=lambda v:v['position'])]
    visits={r['name']:r for r in plan}
    active=set()
    counts=Counter()
    ended=Counter()
    begun=[]
    peak=0
    for e in events:
        k,kind=e['n'],e['kind']
        check(k in visits,'different allocation')
        counts[kind]+=1
        if kind=='completed':
            check(k in active,'completion without a start')
            ended[k]+=1
            active.remove(k)
            continue
        check(kind in ('started','interacted') and k not in active,'unexpected allocation event')
        if kind=='started':
            check(len(begun)<len(plan) and plan[len(begun)]['name']==k,'different start order')
            begun.append(k)
        else:
            check(k in begun and ended[k]>0,'contact without earlier turn')
        check(all(visits[k]['phase']==visits[x]['phase'] for x in active),'overlapping stages')
        active.add(k)
        peak=max(peak,len(active))
        check(peak<=3,'too many concurrent visits')
    check(not active and len(begun)==len(plan) and set(ended)==set(visits),'missing events')
    return dict(peak=peak,counts=counts,independent=len(ended),resumed=sum(x>1 for x in ended.values()))


def review(root,rows,app):
    folder=root/'results'
    logs=history.read(folder/'host-events.json')
    summary=history.read(folder/'host-summary.json')
    check(summary['thread']==history.read(folder/'host-id.json')['threadId'],'different coordinator')
    check(summary['permissions']==history.read(root/'work/permission-sent.json')['notice'],'different reminder')
    check(summary['counts']['subAgentActivity']==len(logs['events']),'host items missing')
    check(sorted(logs['markers'])==[['create_thread','codex_app'],['send_message_to_thread','codex_app']],
          'additional controller messages')
    check(summary['counts']['commandExecution']==app['host']['actions'],'host commands missing')
    check(Counter(summary['rosterPageOrder'])==Counter(r['name'] for r in rows),'unknown assignment')
    again=summary['secondRead']
    check(again['threads']==TOTAL and again['commands']==app['totals']['commands'] and not again['differences'],
          'different desktop capture')
    out=timeline(rows,logs['events'])
    check(out['resumed']==app['totals']['retried'] and out['counts']['completed']==app['totals']['turns'],
          'different continuation count')
    return dict(**out,second_read=again)
