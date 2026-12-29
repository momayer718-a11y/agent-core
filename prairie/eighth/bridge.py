"""Earliest possible contact from dry ground. One extra track can be present."""
from collections import Counter
from itertools import permutations
from gate import PORTS, digits, expand, source, swap_end, swap_start
from relay import NORMAL, More
from replay import concrete, far, free_loop, minimums
from twins import LIVES, OUT, assess
from world import CAP, emit, road, update


def passage(p,e,f,k,h,rule):
    # Track absolute expiration times. Column 3 just received the light cart.
    # If horizontal it crossed e on tick -1. Vertical motion left no film.
    x,edge,t,hits=0,e,0,0
    due=[h,0,0,0,0,0]
    if not p:
        due[e]=h
        j=e if rule=="miss" else swap_end(p,e)
        edge=f[j]
        t=4*k[j]-1
    seen={}
    while t<CAP:
        if t>=due[0]:
            return due[0],0
        x=t%6
        key=x,edge,tuple(max(0,u-t) for u in due)
        if t or rule=="normal":
            if key in seen:
                return 0,hits-seen[key]
            seen[key]=hits
        z=source(p,edge)
        hit=t<due[x] and z==(x+3)%6
        if not t and rule=="miss" or not x and t and rule=="mute":
            hit=False
        hits+=hit and not x
        actual=swap_start(p,edge) if hit else edge
        due[actual]=t+h+1
        y=(x+1)%6
        again=t+1<due[y] and source(p^1,actual)==(y+3)%6
        if not y and rule=="mute":
            again=False
        hits+=again and not y
        j=swap_end(p,actual) if again else actual
        edge=f[j]
        t+=4*k[j]
    return -1,0


def candidates(life,p,e):
    cache={}
    records=[]
    totals=Counter()
    for f in permutations(PORTS):
        if not free_loop(e,f):
            continue
        low=tuple(n//4 for n in minimums(p,f))
        if low not in cache:
            cache[low]=list(expand([0]*6,low,1+life//4))
        for k in cache[low]:
            totals["maps"]+=1
            gap,hits=passage(p,e,f,k,life,"normal")
            if gap<0:
                totals["unknown"]+=1
            elif gap:
                totals["gap"]+=1
            elif not hits:
                totals["quiet"]+=1
            else:
                totals["uses"]+=1
                miss=passage(p,e,f,k,life,"miss")[0]
                mute=passage(p,e,f,k,life,"mute")[0]
                totals["pending"]+=min(miss,mute)<0
                if min(miss,mute)>0:
                    records.append((f,k,hits,miss,mute))
    totals["both"]=len(records)
    assert totals["maps"]==sum(totals[j] for j in ("gap","quiet","uses","unknown"))
    return totals,records


def layouts(p,f,k,cut,limit):
    # Partition into disjoint subcubes. Every decision concerns one physical mirror.
    order=sorted(PORTS,key=lambda i:(k[i],i))
    nodes=0
    leaves=[]
    def next_segment(m,mask,bits):
        if m==6:
            leaves.append((mask,bits))
            return
        j=order[m]
        z=source(p^1,j)*4+(0 if j%2==p else 2)
        goal=source(p,f[j])
        low=4*k[j]
        high=low if k[j]<cut else low+4*(18-sum(k))
        def walk(t,z,mask,bits):
            nonlocal nodes
            while True:
                cell=z//4
                entry=cell<6 and t>1
                if entry and (t<low or cell!=goal) or not entry and t==high:
                    return
                flag=1<<cell
                if not flag&mask:
                    if nodes>=limit:
                        raise More
                    nodes+=1
                    walk(t,z,mask|flag,bits)
                    walk(t,z,mask|flag,bits|flag)
                    return
                z,a=NORMAL[bool(flag&bits)][z]
                if entry:
                    if a==f[j]:
                        next_segment(m+1,mask,bits)
                    return
                assert a==-1
                t+=1
        walk(1,z,mask,bits)
    try:
        next_segment(0,0,0)
    except More:
        return nodes,1,leaves
    return nodes,0,leaves


def east(bits):
    # Rotate the physical board so the rod can start at zero on the initial dry tick.
    return sum(((bits>>j)&1)<<(j+1 if j%6!=5 else j-5) for j in range(36))


def physical(life,p,e,f,k,hits,miss,mute,bits):
    plain=road(6,bits)
    nxt,duration=concrete(plain,p)
    assert nxt==f and tuple(min(t,1+life//4) for t in duration)==k
    z=next(z for z in range(12,16) if z%2==p and
           (plain[z][1] if p else (2 if z==12 else 3))==e)
    assert far(plain,z)
    # The state at tick zero is uniquely determined by the desired arrival at tick one.
    rb=east(bits)
    light,flip=road(6,rb),road(6,~rb)
    b=next(i for i,(v,a) in enumerate(light) if v==z+4)
    light_end,coat=light[b]
    assert coat==(-1 if p else e+1)
    data=[]
    for heavy_mask,landing in [(0,8),((1<<36)-1,6)]:
        heavy=road(6,heavy_mask)
        a=next(i for i,(w,_) in enumerate(heavy) if w==landing)
        heavy_end,c=heavy[a]
        assert c==1 and heavy[heavy_end][1]==-1
        q=update((0,)*6,c,coat,life)
        counts,_,details=assess((heavy,light,flip),(1,heavy_end,light_end,q),life)
        assert counts["uses"] and details[2:5]==[hits,miss,mute]
        assert details[5]==life and counts['strong']
        data.append((a,details))
    assert data[0][1]==data[1][1]
    return (rb,data[0][0],b,*data[0][1])


def earliest():
    census,cases,pieces=[],[],[]
    labels="maps gap quiet uses both unknown pending nodes halted leaves strong every unresolved"
    for life in LIVES:
        budget=200000000
        full=Counter()
        for p in (0,1):
            for e in (2,3):
                counts,short=candidates(life,p,e)
                for f,k,hits,miss,mute in short:
                    nodes,halted,leaves=layouts(p,f,k,1+life//4,min(8000000,budget))
                    budget-=nodes
                    assert budget>=0
                    local=Counter(nodes=nodes,halted=halted,leaves=len(leaves))
                    idx=(life,p,e,digits(f),digits(k))
                    if leaves:
                        # The entire timetable, including all control trajectories up to
                        # their first dry tick, is shared. A trip of at least 4*cut
                        # never returns before drying. Count every disjoint subcube.
                        weight=sum(1<<(36-m.bit_count()) for m,b in leaves)
                        mask,bits=leaves[0]
                        example=physical(life,p,e,f,k,hits,miss,mute,bits)
                        m,b=leaves[-1]
                        other=b|(((1<<36)-1)^m)
                        assert physical(life,p,e,f,k,hits,miss,mute,other)[3:]==example[3:]
                        local["strong"]=weight
                        local["every"]=weight*(min(example[-3:])>0)
                        local["unresolved"]=weight*int(-1 in example[-3:])
                        pieces.append((*idx,mask,bits,1<<(36-mask.bit_count()),*example))
                    del leaves
                    cases.append((*idx,hits,miss,mute,nodes,halted,local['leaves'],local['strong'],
                                  local['every'],local['unresolved']))
                    counts.update(local)
                print(life,p,e,counts,flush=True)
                census.append((life,p,e,*(counts[j] for j in labels.split())))
                full.update(counts)
        print(life,'all',full,flush=True)
    key='life p edge next length '
    emit('bridge.csv','life p edge '+labels,census)
    emit('team.csv',key+'hits miss mute nodes halted leaves strong every unresolved',cases)
    emit('trace.csv',key+'mask bits weight absolute heavy light '+OUT,pieces)


if __name__=="__main__":
    earliest()
