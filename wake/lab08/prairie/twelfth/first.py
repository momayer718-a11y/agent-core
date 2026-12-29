"""All ten-day histories. Aggregate only prefixes with identical readouts."""
from collections import Counter

from dock import (START,SIGNS,step,compare,difference,role,METRICS,add,csv,table,text)

H = 10
SPAN = 4


def run():
    daily,ages,bills,examples = {},{},{},{}
    dates,turns,joint = Counter(),Counter(),Counter()
    for motor in (0,1):
        for mount in SIGNS:
            # State, clamped state, accumulated time differences, trigger
            # evening, entry role, four-evening change and per-lane bills.
            zero = (START,START,0,0,'none','outside',0,0,0,0)
            cells = {zero:[1,'']}
            for t in range(1,H+1):
                nxt = {}
                for state,(count,word) in cells.items():
                    a,b,seen,first,origin,group,ga,gb,la,lb = state
                    for order in range(4):
                        x,s,p = step(a,order,motor,mount,False)
                        y,r,q = step(b,order,motor,mount,True)
                        mark = seen | difference(p,q)
                        assert not mark & ~(1 << motor)
                        ticket,prior,cls = first,origin,group
                        if not first and x[3]==3:
                            assert x==y
                            ticket,prior = t,role(x,motor)
                        if ticket and t-ticket==SPAN:
                            now = role(x,motor)
                            cls = 'rest'
                            if mark and (prior,now)==('street','shaft'):
                                cls = 'corrected'
                            if mark and (prior,now)==('shaft','street'):
                                cls = 'reversed'
                        new = (x,y,mark,ticket,prior,cls,ga+int(s==1 and r!=1),
                               gb+int(s==2 and r!=2),la+int(r==1 and s!=1),
                               lb+int(r==2 and s!=2))
                        child = word+str(order)
                        if new not in nxt:
                            nxt[new] = [count,child]
                        else:
                            nxt[new][0] += count
                            if child<nxt[new][1]:
                                nxt[new][1] = child
                cells = nxt
                assert sum(u[0] for u in cells.values())==4**t
                for state,(n,w) in cells.items():
                    a,b,mark,day,before,cls,ga,gb,la,lb = state
                    metrics = compare(a,b,mark,motor)
                    copies = n*4**(H-t)
                    add(daily,(t,),metrics,copies)
                    if day and day<=H-SPAN and 0<=t-day<=SPAN:
                        add(ages,(t-day,),metrics,copies)
                        if t-day==SPAN:
                            turns[before,role(a,motor),int(bool(mark))] += copies
                    if t!=H:
                        continue
                    dates[day] += n
                    joint[role(a,motor),role(b,motor),int(bool(mark))] += n
                    g,l = ga+gb,la+lb
                    totals = (1,int(g>0),int(l>0),ga,gb,la,lb,int(g>l),int(g==l),int(g<l))
                    for category in ('all',cls):
                        add(bills,(category,),totals,n)
                    labels = [cls+'_'+('gain' if g>l else 'tie' if g==l else 'loss')]
                    if not day:
                        labels.append('no_trigger')
                    if day==H:
                        labels.append('last_trigger')
                    for j,v in enumerate(('tp','fp','fn')):
                        if metrics[2+j]:
                            labels.append(v)
                    if metrics[4] and metrics[3]:
                        labels.append('both_errors')
                    if day and day<H and not mark:
                        labels.append('no_exposure')
                    if metrics[11]:
                        labels.append('live_only')
                    if metrics[12]:
                        labels.append('clamp_only')
                    for label in labels:
                        rank = motor,SIGNS.index(mount),w
                        payload = (motor,text(mount),w,day,before,cls,mark,role(a,motor),
                                   role(b,motor),ga,gb,la,lb)
                        if label not in examples or rank<examples[label][0]:
                            examples[label] = rank,payload
    full = 8*4**H
    assert sum(dates.values())==sum(joint.values())==full
    cohort = sum(dates[t] for t in range(1,H-SPAN+1))
    assert sum(turns.values())==cohort
    for data,denominator in ((daily,full),(ages,cohort)):
        for row in data.values():
            assert row[0]==sum(row[10:14])==denominator
            assert sum(row[2:6])==sum(row[6:10])==2*denominator
    def counted(head,t):
        return csv(head,[(*k,n) for k,n in sorted(t.items())])
    return {'days.csv':table('day,'+METRICS,daily),
            'ages.csv':table('after,'+METRICS,ages),
            'trigger.csv':csv('evening,worlds',sorted(dates.items())),
            'change.csv':counted('at_slip,four_later,affected,worlds',turns),
            'end.csv':counted('live,clamp,affected,worlds',joint),
            'bill.csv':table('group,worlds,has_gain,has_loss,gain_A,gain_B,loss_A,loss_B,'
                             'net_up,net_same,net_down',bills),
            'first_examples.csv':csv('kind,drive,mount,orders,slip,origin,group,changed,'
                                     'live,clamp,gain_A,gain_B,loss_A,loss_B',
                                     [(key,*v[1]) for key,v in sorted(examples.items())])}


if __name__=='__main__':
    for name,data in run().items():
        print(name)
        print(data)
