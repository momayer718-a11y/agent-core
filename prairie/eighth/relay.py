"""Increase the lifetime only. Realize shortlisted return maps with a common mirror board."""
from collections import Counter
from itertools import permutations, islice
from world import CAP, emit, road, update
from gate import PORTS, avoids, complete, digits, expand, lower, run, source
from replay import concrete, far, raw, simple

PER_TABLE = 200000
PER_LIFE = 8000000
SHORTLIST = 20000
NORMAL = (road(6,0),road(6,-1))
FIELDS = "tables gap quiet uses both unknown classes"


def table(p,edge,f,life,room):
    low=lower(p,f)
    cut=1+life//4
    dates=[0]*6
    c=Counter()
    winners=[]
    def step():
        w=complete(dates,low,cut)
        if not w:
            return
        j,d,h=run(p,edge,f,dates,"normal",life)
        a=b=-2
        if j<0 and h>0:
            j,a,_=run(p,edge,f,dates,"miss",life)
            if j<0:
                j,b,_=run(p,edge,f,dates,"mute",life)
        if j>=0:
            assert not dates[j]
            for r in range(low[j],cut+1):
                dates[j]=r
                step()
            dates[j]=0
            return
        c['tables']+=w
        c['classes']+=1
        c['gap']+=w*(d>0)
        c['quiet']+=w*(d==h==0)
        c['uses']+=w*(h>0)
        c['unknown']+=w*(-1 in (d,a,b))
        if a>0 and b>0:
            c['both']+=w
            if room:
                winners.extend(islice(expand(dates,low,cut),room))
    step()
    assert c["tables"]==complete(dates,low,cut)
    assert c["tables"]==c["gap"]+c["quiet"]+c["uses"]
    return c,sorted(winners)[:room]


class More(Exception):
    pass


def construct(p,f,k,cut,room):
    """Start after each horizontal step. Follow a path until the first vertical return."""
    order=sorted(PORTS,key=lambda j:(k[j],j))
    branches=0
    def path(num,mask,bits):
        if num==6:
            return mask,bits
        j=order[num]
        end=source(p^1,j)
        left=4*k[j]
        right=left if k[j]<cut else 4*(18-sum(k)+k[j])
        start=end*4+(0 if j%2==p else 2)

        def walk(t,z,mask,bits):
            nonlocal branches
            while t<=right:
                entering=t>1 and z//4<6
                if entering and (z//4!=source(p,f[j]) or t<left):
                    return None
                if not entering and t==right:
                    return None
                flag=1<<(z//4)
                if not mask&flag:
                    if branches>=room:
                        raise More
                    branches+=1
                    return (walk(t,z,mask|flag,bits) or
                            walk(t,z,mask|flag,bits|flag))
                z,tag=NORMAL[bool(bits&flag)][z]
                if entering:
                    return path(num+1,mask,bits) if tag==f[j] else None
                assert tag<0
                t+=1
            return None
        return walk(1,start,mask,bits)

    try:
        result=path(0,0,0)
    except More:
        return -1,branches,(-1,-1)
    return int(result is not None),branches,result or (-1,-1)


def drive(life,bits,state,rule="ordinary",until_end=False):
    """Direct cell walk. In 'later', only time zero is exempt. In 'stop', none is exempt."""
    plain,other=road(6,bits),road(6,~bits)
    seen={}
    seq=[]
    x,z,q=state
    first_gap=0
    for t in range(CAP):
        if t or rule not in ("miss","later"):
            s=x,z,q
            if s in seen:
                j=seen[s]
                return first_gap,j,seq
            seen[s]=t
        live=q[x]>0 and z//4==(x+3)%6
        if (not t and rule=="miss") or (not x and (rule=="stop" or t and rule=="later")):
            live=False
        prev=x,z,q
        z,i=(other if live else plain)[z]
        if i==0 and rule=="dry":
            i=-1
        q=update(q,i,-1,life)
        seq.append((prev,z,i,int(live)))
        if not q[0]:
            if not until_end:
                return t+1,-1,seq
            first_gap=first_gap or t+1
        x=(x+1)%6
    raise ValueError("unresolved")


def check_winner(p,e,f,k,life,bits):
    plain,other=road(6,bits),road(6,~bits)
    nexts,lengths=concrete(plain,p)
    assert nexts==f and tuple(min(1+life//4,t) for t in lengths)==k
    z=next(z for z in range(12,16) if (z%2==p and
            (plain[z][1] if p else (2 if z==12 else 3))==e))
    assert far(plain,z) and raw(plain,other,z,life)=='uses'
    assert simple(p,e,f,[4*j for j in lengths],life)=='uses'
    start=(0,z,(life,0,0,0,0,0))
    result=[]
    for label,rule in [('normal','ordinary'),('miss','miss'),('mute','later')]:
        j,g,h=run(p,e,f,k,label,life)
        a,prefix,track=drive(life,bits,start,rule)
        assert j<0 and a==g and (not a)==(label=='normal')
        if not a:
            tail=track[prefix:]
            assert h==sum(s[0]==0 and hit for s,_,_,hit in tail)
            cycle=(prefix,len(tail))
        result.append(a)
    assert drive(life,bits,start,'dry')[0]==life
    changes=[]
    for phase,(s,_,_,hit) in enumerate(tail):
        if not s[0] and hit:
            changes.append((life,bits,phase,drive(life,bits,s,'miss')[0],
                            drive(life,bits,s,'stop')[0],drive(life,bits,s,'dry')[0]))
    assert changes
    print('board',bits,z,*cycle,result,'cuts',changes,flush=True)
    return (bits,z,*cycle,*result),changes


def survey():
    overview,attempts,boards,cuts=[],[],[],[]
    for life in range(17,33):
        total=Counter()
        selected=[]
        for p in (0,1):
            for e in (2,3):
                for f in permutations(PORTS):
                    if avoids(f,e):
                        counts,ks=table(p,e,f,life,SHORTLIST-len(selected))
                        selected.extend((p,e,f,k) for k in ks)
                        total.update(counts)
        assert len(selected)==min(total['both'],SHORTLIST) and selected==sorted(set(selected))
        print(life,total,'selected',len(selected),flush=True)
        spent=checked=halt=found=0
        for p,e,f,k in selected:
            if spent>=PER_LIFE:
                break
            ok,n,(mask,bits)=construct(p,f,k,1+life//4,min(PER_TABLE,PER_LIFE-spent))
            spent+=n
            checked+=1
            halt+=ok<0
            attempts.append((life,p,e,digits(f),digits(k),ok,n,mask,bits))
            if ok>0:
                found=1
                stats,local=check_winner(p,e,f,k,life,bits)
                boards.append((life,p,e,digits(f),digits(k),mask,*stats))
                cuts.extend(local)
                break
        overview.append((life,*(total[a] for a in FIELDS.split()),checked,halt,spent,found))
        print('attempts',checked,halt,spent,found,flush=True)
        if found:
            break
    emit('relay.csv','life '+FIELDS+' checked halted nodes found',overview)
    # Compress runs of fully rejected candidates per group if there are many.
    summary=Counter()
    for l,p,e,f,k,ok,n,mask,bits in attempts:
        summary[l,p,e,f,ok,'tables']+=1
        summary[l,p,e,f,ok,'nodes']+=n
    emit('sweep.csv','life p edge next outcome tables nodes',
         [(*key,summary[(*key,'tables')],summary[(*key,'nodes')])
          for key in sorted({r[:-1] for r in summary})])
    emit('handoff.csv','life p edge next length mask bits light prefix period gap miss mute',boards)
    emit('cross.csv','life bits phase miss stop dry',cuts)


if __name__=="__main__":
    survey()
