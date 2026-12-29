"""A previously unseen delivery absence on a live film or an unperturbed tape."""
from channels import frames,read,pack,connected,loop,film,measure,Trace,encode,table,wet,ZERO

BODY = ('id phase misses arm status prefix length kind first_bad first_good steady '
        'bad wet uses passes hit moves')
PAIR = ('id phase misses scope agenda state status film stock move service amount '
        'volume wet_original wet_pair all_dose all_mass joint ports intact vertices')
MAX_ARM = 200000
MAX_PAIR = 1000000


def classify(t):
    return 'intact' if not t.first_loss else 'late' if t.first_loss>1 else (
        'recovered' if t.steady else 'unstable' if t.first else 'gone')


def compare(x,y):
    return 'both' if x and y else 'live' if x else 'tape' if y else 'neither'


def supply(arm,h,t):
    return film(h) if arm=='live' else film(t) if arm=='tape' else ZERO


def advance(b,arm,h,t,i,n):
    m = '-' if i<n else b.choose(h)
    z = supply(arm,h,t)
    return m,z,b.step(h,m,z)


def alone(b,arm,seq,n):
    # Build the trace from the first morning after day zero. Include any forced
    # days only in the prefix. The tape phase is part of its state.
    seen = {}
    h = seq[0]
    states,word = [],[]
    for i in range(MAX_ARM+2):
        p = i%len(seq)
        key = h,p if arm=='tape' else 0
        if i>=n:
            if key in seen:
                return Trace(tuple(states),''.join(word),seen[key])
            if i>MAX_ARM:
                return None
            seen[key] = len(states)
        m,_,future = advance(b,arm,h,seq[p],i,n)
        if i:
            states.append(h)
            word.append(m)
        h = future
    raise AssertionError('time cap')


def differences(b,seq,n):
    seen = set()
    h = t = seq[0]
    first = [0]*8
    for i in range(MAX_PAIR+1):
        p = i%len(seq)
        ref = seq[p]
        if i>=n:
            key = h,t,p
            if key in seen:
                return first,len(seen)
            if len(seen)>=MAX_PAIR:
                return None,len(seen)
            seen.add(key)
        u,g,x = advance(b,'live',h,ref,i,n)
        v,z,y = advance(b,'tape',t,ref,i,n)
        for j,event in enumerate((g!=z,h!=t,u!=v,connected(h)!=connected(t),sum(g)!=sum(z),
                                  sum(h)!=sum(t),wet(h)!=wet(ref),wet(h)!=wet(t))):
            if event and not first[j]:
                assert i
                first[j] = i
        if not i:
            assert x==y
        h,t = x,y
    return None,len(seen)


def tables():
    rows,compared = [],[]
    selected = {int(e['id']) for e in read('return.tsv') if e['main']=='1' or e['id']=='37920'}
    for f in frames():
        if f.n not in selected:
            continue
        b,m = f.rig,f.rescue
        normal = loop(b.run(f.broken,film))
        for p in range(len(normal)):
            seq = normal[p:]+normal[:p]
            for j,h in enumerate(seq):
                for arm in ['tape','live']:
                    assert advance(b,arm,h,h,j,0)[-1]==seq[(j+1)%len(seq)]
            for n in (1,2):
                key = f.n,p,n
                a = {}
                for arm in ('live','tape','drain'):
                    tr = alone(b,arm,seq,n)
                    if tr is None:
                        rows.append((*key,arm,'limit',*(['.']*12)))
                        continue
                    x = measure(tr,m)
                    a[arm] = x
                    rows.append((*key,arm,'closed',tr.start,x.length,classify(x),x.first_loss,x.first,
                                 x.steady,x.bad,x.wet,x.use,int(x.steady and x.use>0),
                                 pack(tr.states[0]),encode(tr)))
                prefix = (*key,'adverse' if f.n==37920 else 'main',len(seq),pack(seq[0]))
                diff,num = differences(b,seq,n)
                if diff is None or not all(j in a for j in ('live','tape')):
                    compared.append((*prefix,'limit',*(['.']*13),num))
                    continue
                assert not diff[0] or 0<diff[6]<=diff[0]
                assert not diff[1] or 0<diff[0]<diff[1]
                x,y = a['live'],a['tape']
                compared.append((*prefix,'closed',*diff,int(not diff[4]),int(not diff[5]),
                                 compare(x.steady and x.use,y.steady and y.use),
                                 compare(x.steady,y.steady),compare(not x.first_loss,not y.first_loss),num))
    assert len(compared)==982 and len(rows)==2946
    return {'absent.tsv':table(BODY,rows),'paired.tsv':table(PAIR,compared)}
