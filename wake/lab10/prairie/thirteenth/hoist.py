"""Constant-power shafts, a differential lift and a sliding output sleeve."""
from csv import writer
from fractions import Fraction as F
from functools import lru_cache
from io import StringIO
from itertools import product
from pathlib import Path


def tab(rows):
    buf = StringIO()
    writer(buf, lineterminator='\n').writerows(rows)
    return buf.getvalue().encode()


def save(files):
    for name, data in files.items():
        with Path(name).open('xb') as f:
            f.write(data)


def grid():
    for m in range(2,7):
        for params in product(range(m),(1,2,4),(1,2),range(1,7),range(1,7),(0,2),range(4)):
            yield m,*params


def sockets(m,j):
    wire = list(range(1,m))
    wire.insert(j,0)
    return tuple(wire)


class Sleeve:
    def __init__(self, m, q4):
        self.m = m
        self.place = 0
        self.phase = F(q4,4)
        self.steps = 0

    def advance(self, delta):
        self.phase += abs(delta)
        assert 0 <= self.phase <= 1
        if self.phase == 1:
            self.place = (self.place+1)%self.m
            self.steps += 1
            self.phase = F(0)


@lru_cache(maxsize=512)
def ideal(m,b,c,load,right):
    resistance = [b]*m
    resistance[0] += c+load
    resistance[right] += c
    speeds = tuple(F(1,r) for r in resistance)
    return speeds, F(0)


@lru_cache(maxsize=65536)
def arc(speeds,right,brake,c,b,load,remaining,room):
    left, other = speeds[0], speeds[right]
    dv = abs(other-left)
    duration = remaining/left
    if dv and room is not None:
        duration = min(duration, room/dv)
    dx = left*duration
    relative = dv*duration
    heat = brake*relative
    lift = c*(left+other)*duration
    drag = b*sum(speeds)*duration
    assert len(speeds)*duration == drag+lift+heat+load*dx
    return dx,relative,duration,lift,drag,heat


def simulate(case,arm,law=ideal,trace=None):
    m,j,b,c,w,h,g,q4 = case
    line = sockets(m,j)
    sleeve = Sleeve(m,q4)
    engaged = arm != 'empty'
    coupled = arm != 'fixed'
    pulls = arm in ('cargo','balance','fixed')
    price = w if pulls else 0
    aid = w if arm == 'balance' else 0
    shoe = w if arm == 'friction' else 0
    total = remote = losses = raised = given = waste = index_heat = F(0)
    segments = 0
    before = at_top = None
    for stage, distance in enumerate((1,g,h,1)):
        remaining = F(distance)
        taut = stage == 2 and engaged
        load = (price-aid+shoe) if taut else 0
        if stage == 2:
            before = sleeve.steps
        while remaining:
            if segments == 128:
                return None
            segments += 1
            old = sleeve.place
            outlet = line[old]
            speeds,brake = law(m,b,c,load,outlet)
            gap = 1-sleeve.phase if coupled else None
            delta,difference,dt,lift,drag,heat = arc(
                speeds,outlet,brake,c,b,load,remaining,gap)
            if coupled:
                sleeve.advance(difference)
            if trace is not None:
                trace.append((stage,total,dt,old,speeds[0],speeds[outlet],
                              delta,load,lift,sleeve.place,sleeve.phase))
            if taut:
                raised += price*delta
                given += aid*delta
                waste += shoe*delta
            total += dt
            remote += lift
            losses += drag
            index_heat += heat
            remaining -= delta
        if stage == 2:
            at_top = sleeve.steps
    assert m*total+given == losses+raised+remote+waste+index_heat
    # Freeze the selector and stop only the left source after discharge.
    outlet = line[sleeve.place]
    rates,_ = law(m,b,c,0,outlet)
    operating = (rates[0]+rates[outlet])/2
    stopped = list(rates)
    stopped[0] = F(0)
    loses_right = int(stopped[outlet] == 0)
    return (before,at_top,sleeve.steps,sleeve.place,sleeve.phase,total,raised,
            given,waste,remote,losses,index_heat,operating,loses_right,segments)


KEY = ['m','j','b','C','W','H','g','q4']
FIELDS = ['before','at_top','steps','end','residual','time','raised','aid',
          'friction','remote_work','base_loss','index_loss','after_speed','right_stops','segments']
