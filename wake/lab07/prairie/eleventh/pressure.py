"""The original pressure experiment; m is identified outside the flow function."""
from itertools import product
from channels import (frames,measure,loop,day,encode,pack,connected,table,
                      current,film,cap_outlet,drain,discharge)

ARM = 'id arm touch steady live uses lost recurring period first_count prefix word key'
PAIR = ('id initial rescue was_once inherited8 only_e need day dawn flux paint '
        'u_wet u_repeat v_wet v_repeat v_stable main disappearance phases '
        'no_return no_road any_drop dry_again both strong')
CUT = ('id phase state return_kind return_steady return_wet return_uses return_path '
       'ban_kind ban_steady ban_wet ban_path joint')
FLOW = 'wet a b c d x e outside coating conducts'


def kind(t):
    return 'holds' if not t.first_loss else 'back' if t.steady else 'flicker' if t.first else 'lost'


def arm(n,name,tr,m):
    t = measure(tr,m)
    return (n,name,*t,tr.moves.count(m),tr.start,encode(tr),pack(min(loop(tr))))


def check_flow():
    for mask in product(range(2),repeat=6):
        value = discharge(mask)
        assert bool(value)==connected(mask)
        assert not any(current(mask,True))
        yield pack(mask),*current(mask),value,pack(film(mask)),int(connected(mask))


def first(frame):
    n,e,b,base,m = frame.n,frame.source,frame.rig,frame.plain,frame.rescue
    f = frame.broken
    open_run = b.run(f,film)
    closed = b.run(f,cap_outlet)
    external = b.run(f,drain)
    assert closed==external==base
    suppressed = b.run(f,film,ban=m)
    needed = int(not any(connected(h) for h in suppressed.states))
    u,v = measure(base,m),measure(open_run,m)
    assert v.first==u.first
    i = u.first-1
    assert base.moves[:i]==open_run.moves[:i] and base.states[:i+1]==open_run.states[:i+1]
    assert not any(discharge(s) for s in base.states[:i])
    h = base.states[i]
    assert discharge(h) and not any(cap_outlet(h))
    once = int(not u.use and base.moves.count(m)==1)
    main = int(needed and once and v.steady and v.use>0)
    clean = int(u.wet=='none' and v.wet=='all')
    tests = []
    lack = road = dropped = dry = 0
    if main:
        for j,state in enumerate(loop(open_run)):
            plain = b.run(state,drain)
            muted = b.run(state,film,ban=m)
            x,y = measure(plain,m),measure(muted,m)
            lack += not x.use
            road += not y.steady
            dropped += bool(y.first_loss)
            dry += x.wet=='none'
            tests.append((n,j,pack(state),kind(x),x.steady,x.wet,x.use,encode(plain),
                          kind(y),y.steady,y.wet,encode(muted),int(not x.use and not y.steady)))
    both = int(main and lack==road==len(tests))
    row = (n,e['initial'],m,once,e['retired'],e['main'],needed,u.first,pack(h),
           discharge(h),pack(film(h)),u.wet,u.use,v.wet,v.use,v.steady,main,clean,len(tests),
           lack,road,dropped,dry,both,int(both and clean))
    trajectories = [arm(n,key,a,m) for key,a in [('drain',external),('plug',closed),('live',open_run),
                                                  ('bar',suppressed)]]
    return row,trajectories,tests


def tables():
    summary,runs,cuts = [],[],[]
    for f in frames():
        a,b,c = first(f)
        summary.append(a)
        runs.extend(b)
        cuts.extend(c)
    assert len(summary)==718 and len(runs)==2872
    return {'masks.tsv':table(FLOW,check_flow()),'return.tsv':table(PAIR,summary),
            'arms.tsv':table(ARM,runs),'cuts.tsv':table(CUT,cuts)}
