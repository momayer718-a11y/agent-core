"""Read-only replays, including the examples used for the diagrams."""
from functools import cache
from audit_tracks import numbers,table
from first import score,TAGS
from limits import canonical,period
from returns import rides,rounds,closed,qualify,replay,digits
from springs import Springs
from yard import csv,show,transplant,yard

NAMES = ('F','A1','A2','A3','N')
STORIES = {'calendar':(3,2,2,5,3231,321),'separate':(4,2,0,174,2312,312)}
SPRING = 4,2,2,1,231131


@cache
def board(L):
    return yard(L)


def rigid():
    for name in ('first_examples','late_examples'):
        for r in table(name):
            L,h,j = numbers(r,'L h j')
            out,paths = board(L)
            if name=='first_examples':
                a = int(r['seed'])
                word = r['word'].strip('-')
                assert len(word)==h
            else:
                a = canonical(int(r['phase']),L)
                word = ''
                for slot_pair in r['blocks'].strip('-').split():
                    index,value = slot_pair.split('-')
                    block = ['1']*period(L)
                    block[int(index)-1] = value
                    word += ''.join(block)
                word += '1'*h
            t = out[a][0]
            n = paths[a][0]
            b = out[n][0]
            f,*alt = paths[n]
            e,D = out[f][0],f^n
            assert t!=b and j!=b and (j==t)==(r['claim']=='old')
            changes = 0
            for k in map(int,word):
                changes += out[f][k]!=out[n][k]
                f,n,*alt = [paths[s][k] for s in [f,n,*alt]]
            q,p = transplant(f,n,D)
            bundle = tuple(out[s][0] for s in (f,n,q,p))
            side = [out[s][0] for s in alt]
            passed = score(j,e,*bundle,side)
            if name=='first_examples':
                assert (t,b,e,*bundle,changes)==numbers(r,'t b immediate F N R P rerouted')
                assert r['alternatives']==show(side) and TAGS.index(r['kind'])+1 in passed
            else:
                assert numbers(r,'F N')==(f,n) and r['alternatives']==show(alt)
                assert 8 in passed and r['next_count']=='0' and r['next']=='-'


def idle_trace(L,g,p,rest,word):
    m = Springs(L,g,rest,board(L))
    b,D,states = m.setup(p)
    area = m.plane(D)
    e = m.read[states[0]&m.mask]
    moved = 0
    resets = [0]*5
    rows = []
    for h,i in enumerate([*map(int,str(word)),None]):
        f,*_,n = states
        for name,s,drop in zip(NAMES,states,resets):
            pos = s&m.mask
            rows.append((h,name,pos,digits(m.ages(s)),m.read[pos],drop,
                         i or '-',m.exits[pos][i] if i else '-'))
        if i is not None:
            moved += m.exits[f&m.mask][i]!=m.exits[n&m.mask][i]
            next_states,marks = zip(*(m.options(s)[i] for s in states))
            states = next_states
            if h+1>=g:
                resets = [a|d for a,d in zip(resets,marks)]
    return m,rows,states,b,D,e,resets,moved,area


def local_examples():
    for r in table('spring_examples'):
        L,g,p,rest,word,j,h = numbers(r,'L g p rest word j h')
        m,_,states,b,D,e,resets,moved,area = idle_trace(L,g,p,rest,word)
        u,*side,v = [s&m.mask for s in states]
        assert numbers(r,'b D immediate F N fell_F fell_N moved')==(b,D,e,u,v,resets[0],resets[4],moved)
        assert r['exit_N']==str(m.read[v]) and r['alt_exits']==show(m.read[s] for s in side)
        assert len(str(word))==h and j==m.read[u] and (j==0)==(r['claim']=='old')
        assert j not in (e,b,m.read[v]) and j not in [m.read[s] for s in side]
        together = resets[0]&resets[4]
        tests = ((u^v)&D==0,(states[0]^states[4])&area==0,together&D==D,
                 together==m.mask,m.read[rest]!=j)
        depth = next((k for k,x in enumerate(tests,1) if not x),6)
        acceptable = []
        if depth==6:
            for i in (1,2,3):
                after = [m.options(s)[i][0] for s in states]
                if qualify(after,m.read,m.mask,area,(e,b,m.read[rest]))==j:
                    acceptable.append(i)
        assert numbers(r,'level next_count')==(depth,len(acceptable))
        assert r['keep']==(show(acceptable) or '-')


def timeline(L,g,p,rest,paint,seq,j):
    m = Springs(L,g,rest,board(L))
    b,D,shots = m.setup(p)
    guide,order = tuple(map(int,str(paint))),tuple(map(int,str(seq)))
    trip = rides(m,guide)
    turn = rounds(trip,order)
    skip,stream = closed(shots,turn)
    area = m.plane(D)
    blocked = b,m.read[shots[0]&m.mask],m.read[rest]
    period_length = len(stream)-skip
    selected = []
    trace = []
    for k,(states,*_) in enumerate(stream):
        good = k>=skip and qualify(states,m.read,m.mask,area,blocked)==j
        if good:
            selected.append(k-skip)
        for lab,s in zip(NAMES,states):
            start = s
            back,leave = [],[]
            dropped = 0
            for lane in order:
                s,d,i,o = trip(s,lane)
                dropped |= d
                back.append(i)
                leave.append(o)
            trace.append((k,k-skip if k>=skip else '-',lab,start&m.mask,digits(m.ages(start)),
                          m.read[start&m.mask],digits(back),digits(leave),dropped,int(good)))
    meet = replay(m,trip,order,shots[0],shots[-1])
    return trace,skip,period_length,selected,meet


def loop_examples():
    for r in table('return_examples'):
        *_,skip,size,hits,meet = timeline(*numbers(r,'L g p rest guide order j'))
        assert numbers(r,'skip period replay_meets every')==(skip,size,meet,int(size==len(hits)))
        assert r['hits']==show(hits)


def run():
    rows = idle_trace(*SPRING)[1]
    steps = []
    for case,args in STORIES.items():
        timeline_rows = timeline(*args,0)[0]
        steps.extend((case,*r) for r in timeline_rows)
    return {
        'relay.csv':csv('h,branch,points,ages,read,reset_since_start,next_entry,next_exit',rows),
        'calendar.csv':csv('case,elapsed,offset,branch,points,ages,read,returns,departures,'
                           'reset_in_next_round,passes_here',steps)}


def check():
    rigid()
    local_examples()
    loop_examples()
    print('All supplied example trajectories replayed.',flush=True)
