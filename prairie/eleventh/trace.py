"""Record the first preregistered example. Timesteps are labeled at their END."""
import sys
from loop import at
from witness import load, leaders, replay
from world import table

LABELS = ('on','off','block','other','give','take')
TRACE = ('phase mode before0 before1 after0 after1 q_before q_after covered skip '
         'exchange a_left b_left')
CROSS = ('n id draw life a phase k b wet read car pose_on pose_off equal_films '
         'all_same_on all_same_off')
CUT = 'mute watch phase until_dry'


def duration(s, life):
    return '.'.join(str(life-t) for t in s[1])


def swap(u,v,j):
    def change(x,y):
        pair = list(x[0])
        pair[j] = y[0][j]
        return tuple(pair), x[1]
    return change(u,v),change(v,u)


def exchange(v):
    x,t,born,read,move,path,dry,yes,no = replay(v)
    j = v['reader']-1
    assert v['writer'] in (1,2) and j==2-v['writer']
    u,h = x[-1],move(x[-2],skip=v['a'])
    for _ in range(v['gap']):
        u,h = move(u),move(h)
    left,right = swap(u,h,j)
    assert left==h and right==u and u!=h
    return (*[v[k] for k in 'n id draw life a phase k b wet'.split()],v['wet']+v['gap'],
            j,u[0][j],h[0][j],int(u[1]==h[1]),int(right==u),int(left==h))


def scene(v):
    x,times,born,read,move,path,dry,yes,no = replay(v)
    a,b,w,gap,life,other = (v[k] for k in 'a b wet gap life aside'.split())
    assert (a,b,w,gap,life,other,born,read)==(11,12,20,6,8,2,9,17)
    states = dict.fromkeys(LABELS, x[0])
    rows = []
    for tick in range(144):
        effects = {}
        next_states = {}
        for label,s in states.items():
            cover = a if label=='block' and tick==w+gap else -1
            skip = a if tick in times[:-1] else -1
            if tick==w:
                if label in ('off','give'):
                    skip = a
                if label=='other':
                    skip = other
            flip = int(tick==w+gap and label in ('give','take'))
            next_states[label] = move(s,cover=cover,skip=skip)
            effects[label] = cover,skip,flip
        if tick==w+gap:
            next_states['give'],next_states['take'] = swap(
                next_states['give'],next_states['take'],v['reader']-1)
        for label,s in states.items():
            u = next_states[label]
            rows.append((tick,label,*s[0],*u[0],duration(s,life),duration(u,life),
                         *effects[label],life-u[1][a],life-u[1][b]))
        if tick>=w+gap:
            assert next_states['on']==next_states['give']
            assert next_states['block']==next_states['take']==next_states['off']
        if tick>=w:
            for label in ('on','other'):
                assert all(next_states[label][1][k]<life for k in (a,b))
        if tick>=33:
            assert next_states['off'][1][b]==life
        if tick==w+gap:
            assert next_states['on'][0][0]//4==16 and next_states['off'][0][0]//4==6
            assert next_states['off'][1]==next_states['on'][1]
        states = next_states
    assert not any(at(z,b) for z in no[1])
    cuts = []
    for block,watch in [(a,b),(b,a)]:
        for j,s in enumerate(yes[1]):
            if at(s,block):
                dt = dry(path(s,cover=block,stop=watch),watch)
                assert dt>0
                cuts.append((block,watch,j,dt))
    return rows,cuts


def run(write=False):
    rows=load()
    lead, second, adverse = leaders(rows)
    assert lead==second
    data,cuts=scene(lead)
    table('trace.csv',TRACE,data,write)
    table('gate.csv',CUT,cuts,write)
    swaps = [exchange(v) for v in rows if v['level']==5]
    assert len(swaps)==112
    table('switch.csv',CROSS,swaps,write)
    print('Film-for-film comparison, targeted swaps and reciprocal cuts:',len(data),len(swaps),len(cuts))


if __name__=='__main__':
    run('--write' in sys.argv)
