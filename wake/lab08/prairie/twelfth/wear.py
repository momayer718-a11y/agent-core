"""Couple three devices. One returning blow can bend a rod stop by one notch."""
from collections import Counter,deque
from fractions import Fraction as F
from functools import cache

from dock import START,contact,inlet,selected,csv,text
from settle import ratio,row

C = 3
DEVICES = ('plain','far','near')
BEGIN = ((START,START,START),(0,0),0,None)
FIELDS = ('days','plain','far','near','improve','harm','only_far','only_far_wrong',
          'both_controls','miss_wrong','turn','strict','reverse','reverse_after_miss',
          'late_rate','far_gain_shaft','far_gain_street','far_loss_shaft','far_loss_street',
          'near_gain_shaft','near_gain_street','near_loss_shaft','near_loss_street')


def side(a,m):
    return -1 if selected(a)<0 else int(selected(a)==m)


def width(sign,scar,kind):
    # scar gives the full end hit from the opposite direction.
    return C-int((kind==1 and scar==-sign) or (kind==2 and scar==sign))


@cache
def act(states,scars,phase,pulses,k):
    after,served = [],[]
    cuts = list(scars)
    for i,u in enumerate(pulses):
        if not cuts[i]:
            assert states[0][i]==states[1][i]==states[2][i]
            if states[0][i]*phase*u==-C:
                cuts[i] = -phase*u
    for kind,z in enumerate(states):
        a,g = contact(z,phase,pulses,C,k)
        p = [min(width(1,cuts[i],kind),max(-width(-1,cuts[i],kind),a[i]))
             for i in (0,1)]
        h = z[2] if abs(p[0])==abs(p[1]) else int(abs(p[0])<abs(p[1]))
        after.append((p[0],p[1],h,a[3]))
        served.append(g)
    for i in (0,1):
        if cuts[i]!=scars[i]:
            assert all(s!=1<<i for s in served)
    assert after[0][3]==after[1][3]==after[2][3]
    return tuple(after),tuple(cuts),tuple(served)


def go(z,job,m,k,d):
    states,scars,pending,hit = z
    phase = -1 if states[0][3]==k else 1
    shaft = 1 if pending else phase
    pulses = inlet(job,m,(1,1),shaft)
    after,cuts,g = act(states,scars,phase,pulses,k)
    rem = max(0,pending-1)
    if phase==1 and after[0][3]==k:
        rem = d
    if hit is None and shaft==-1 and pulses[m]:
        hit = tuple((int(s==1<<m),side(a,m)) for s,a in zip(g,after))
    return (after,cuts,rem,hit),g


def settled(z,m):
    states,scars,pending,hit = z
    if hit is None or pending:
        return False
    return all(a[m]==width(1,scars[m],kind) and
               a[1-m]==-width(-1,scars[1-m],kind) for kind,a in enumerate(states))


def assess(z,m):
    states,scars,pending,hit = z
    p,f,n = (side(a,m) for a in states)
    assert min(p,f,n)>=0
    missed = not hit[1][0]
    start = hit[1][1]
    strict = missed and start==0 and f and not p and not n
    reverse = start==1 and not f and p and n
    return {'plain':p,'far':f,'near':n,'improve':f>p,'harm':f<p,
            'only_far':f and not p and not n,'only_far_wrong':not f and p and n,
            'both_controls':p and n,'miss_wrong':missed and start==0,
            'turn':start==0 and f,'strict':strict,'reverse':reverse,
            'reverse_after_miss':reverse and missed,'late_rate':F(1,2)}


def daily(m,k,d,w,label):
    z = BEGIN
    records = []
    for t,j in enumerate(map(int,w),1):
        old = z
        z,serv = go(old,j,m,k,d)
        phase = -1 if old[0][0][3]==k else 1
        shaft = 1 if old[2] else phase
        first = int(old[3] is None and z[3] is not None)
        for name,a,g in zip(DEVICES,z[0],serv):
            records.append((k,d,label,m,t,j,phase,shaft,first,name,a[0],a[1],a[2],
                            selected(a),a[3],text(z[1]),g))
    assert settled(z,m) and assess(z,m)[label]
    return records


def cell(k,d):
    joint,scores = Counter(),Counter()
    examples = {}
    for m in (0,1):
        # Breadth first to keep shortest words, followed by a probability pass.
        available = [BEGIN]
        path = {BEGIN:''}
        edges = {}
        degree = Counter()
        for z in available:
            edges[z] = []
            if settled(z,m):
                continue
            for job in range(4):
                v,g = go(z,job,m,k,d)
                edges[z].append((v,g))
                if v!=z:
                    degree[v] += 1
                if v not in path:
                    path[v] = path[z]+str(job)
                    available.append(v)
        waiting = deque([BEGIN])
        mass = Counter({BEGIN:F(1,2)})
        while waiting:
            z = waiting.popleft()
            if not edges[z]:
                values = assess(z,m)
                p = mass[z]
                for key,flag in values.items():
                    scores[key] += p*flag
                    if flag and key in ('strict','reverse','harm','only_far_wrong'):
                        rank = len(path[z]),m,path[z]
                        if key not in examples or rank<examples[key]:
                            examples[key] = rank
                joint[m,*z[1],*(v for pair in z[3] for v in pair),
                      *(side(a,m) for a in z[0])] += p
                continue
            unit = mass[z]/sum(v!=z for v,g in edges[z])
            scores['days'] += 4*unit
            for v,g in edges[z]:
                if v!=z:
                    degree[v] -= 1
                    mass[v] += unit
                    if not degree[v]:
                        waiting.append(v)
                for i in (1,2):
                    if g[0]==g[i]:
                        continue
                    for j,key in ((i,'gain'),(0,'loss')):
                        if g[j]:
                            lane = 'shaft' if g[j]==1<<m else 'street'
                            scores['_'.join((DEVICES[i],key,lane))] += unit
        assert all(x==0 for x in degree.values())
    assert sum(joint.values())==1
    assert scores['far']-scores['plain']==scores['improve']-scores['harm']
    return row(scores[x] for x in FIELDS),joint,examples


def run():
    rows,joints,cases,history = [],[],[],[]
    for k in (3,6):
        for d in (0,1,5,7,20):
            scores,joint,examples = cell(k,d)
            rows.append((k,d,*scores))
            joints.extend((k,d,*v,ratio(p)) for v,p in sorted(joint.items()))
            for label,(days,m,w) in sorted(examples.items()):
                word = ' '.join(w[i:i+4] for i in range(0,len(w),4))
                cases.append((k,d,label,days,m,word))
                history.extend(daily(m,k,d,w,label))
    act.cache_clear()
    return {'wear.csv':csv('K,d,'+','.join(FIELDS),rows),
            'wear_joint.csv':csv('K,d,drive,hit_A,hit_B,plain_catch,plain_early,far_catch,'
                                 'far_early,near_catch,near_early,plain,far,near,mass',joints),
            'wear_examples.csv':csv('K,d,kind,days,drive,orders',cases),
            'wear_diary.csv':csv('K,d,kind,drive,day,job,cam,shaft,first_changed,device,A,B,'
                                 'slider,active,weight,scars,caught',history)}


if __name__=='__main__':
    print(run()['wear.csv'])
